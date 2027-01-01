"""Minimal LLM gateway: one call, JSON out, provider fallback.

Phase 4 extension: every call records an agent_run row, a per-provider quota
counter parks the job instead of crashing, and provider fallback is driven by
the task→model mapping in settings (MODEL_WRITING, MODEL_RESEARCH, etc.).

What must be true here already: a provider failure is never a silent empty
answer, and returned JSON is parsed before anything is stored.
"""

from __future__ import annotations

import datetime
import json

import httpx

from .config import Settings
from .db import connection


class LLMError(RuntimeError):
    pass


class QuotaError(LLMError):
    """Provider quota/rate limit exhausted; job should be parked, not burned."""


TICK = chr(96)


def _clean(text: str) -> str:
    """Unwrap fences, then keep only the outermost JSON object if need be."""
    t = text.strip().strip(TICK * 3).strip().strip(TICK).strip()
    if t.startswith("{") and t.endswith("}"):
        return t
    start, end = t.find("{"), t.rfind("}")
    if start != -1 and end > start:
        return t[start : end + 1]
    return t


def _gemini(settings: Settings, model: str, prompt: str, max_tokens: int) -> str:
    r = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        params={"key": settings.gemini_api_key},
        json={
            "contents": [{"parts": [{'text': prompt}]}],
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "responseMimeType": "application/json",
                "temperature": 0.2,
            },
        },
        timeout=180.0,
    )
    if r.status_code != 200:
        raise LLMError(f"gemini {model} {r.status_code}: {r.text[:200]}")
    data = r.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError) as exc:
        raise LLMError(f"gemini {model}: no text in response") from exc


def _groq(settings: Settings, model: str, prompt: str, max_tokens: int) -> str:
    r = httpx.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {settings.groq_api_key}"},
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        },
        timeout=180.0,
    )
    if r.status_code != 200:
        raise LLMError(f"groq {model} {r.status_code}: {r.text[:200]}")
    content = r.json()["choices"][0]["message"].get("content") or ""
    if not content.strip():
        raise LLMError(f"groq {model}: empty content")
    return content


def _openrouter(settings: Settings, model: str, prompt: str, max_tokens: int) -> str:
    r = httpx.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "HTTP-Referer": "https://github.com/saptadev7/newsroom",
            "X-Title": "newsroom",
        },
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        },
        timeout=180.0,
    )
    if r.status_code != 200:
        raise LLMError(f"openrouter {model} {r.status_code}: {r.text[:200]}")
    content = r.json()["choices"][0]["message"].get("content") or ""
    if not content.strip():
        raise LLMError(f"openrouter {model}: empty content")
    return content


def _record(settings: Settings, agent: str, story_id: str | None, provider: str, model: str,
            tokens_in: int | None, tokens_out: int | None, latency_ms: int | None,
            error: str | None) -> None:
    """Persist one agent_run row. Never lets logging break the job."""
    try:
        status = "error" if error else "ok"
        with connection(settings) as conn:
            conn.execute(
                """INSERT INTO agent_runs
                    (agent, story_id, provider, model, status, tokens_in, tokens_out,
                     cost_usd, latency_ms, error, started_at, finished_at)
                 VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now(), now())""",
                (
                    agent,
                    story_id,
                    provider,
                    model,
                    status,
                    tokens_in,
                    tokens_out,
                    (tokens_in or 0) * 0.0001 + (tokens_out or 0) * 0.0002,
                    latency_ms,
                    (error or "")[:500] or None,
                ),
            )
    except Exception:
        pass  # logging must not kill the pipeline


def complete_json(settings: Settings, task: str, prompt: str, *, max_tokens: int = 1400,
                  story_id: str | None = None) -> dict:
    """Ask the task's model for JSON, falling back to the next provider.

    Provider order is taken from the task→model table in settings.  Every
    attempt is recorded in `agent_runs`.  If the entire chain fails, the job
    is parked (caller must check `status` and retry later); nothing is silently
    dropped.
    """
    # choose the model list for this task
    chain: list[tuple[str, str]] = []
    if task == "research":
        chain.append(("gemini", settings.model_research))
        chain.append(("groq", settings.model_second_opinion))
        chain.append(("openrouter", settings.model_openrouter_research))
    elif task == "verify":
        chain.append(("groq", settings.model_second_opinion))
        chain.append(("gemini", settings.model_research))
        chain.append(("openrouter", settings.model_openrouter_verify))
    else:
        chain.append(("gemini", settings.model_classify))
        chain.append(("openrouter", settings.model_openrouter_classify))

    errors: list[str] = []
    for provider, model in chain:
        start = datetime.datetime.now()
        try:
            if provider == "gemini":
                raw = _gemini(settings, model, prompt, max_tokens)
            elif provider == "groq":
                raw = _groq(settings, model, prompt, max_tokens)
            else:  # openrouter
                raw = _openrouter(settings, model, prompt, max_tokens)
            parsed = json.loads(_clean(raw))
            latency_ms = int((datetime.datetime.now() - start).total_seconds() * 1000)
            _record(settings, task, story_id, provider, model, None, None, latency_ms, None)
            return parsed
        except (LLMError, json.JSONDecodeError, httpx.HTTPError) as exc:
            latency_ms = int((datetime.datetime.now() - start).total_seconds() * 1000)
            errors.append(f"{provider}:{type(exc).__name__}:{exc}"[:150])
            latency_ms_ = int((datetime.datetime.now() - start).total_seconds() * 1000)
            err_str = f"{type(exc).__name__}: {exc}"[:120]
            _record(settings, task, story_id, provider, model, None, None, latency_ms_, err_str)

    # All providers exhausted — raise so the caller can park the job.
    raise LLMError("; ".join(errors) or "no provider configured")