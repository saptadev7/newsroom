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

# A tick runs every 10 minutes, so no single LLM call may hold the worker for
# long: a dead provider must cost seconds, and the whole provider chain must
# give up inside the tick's own budget rather than across it.
HTTP_TIMEOUT = httpx.Timeout(45.0, connect=10.0, write=10.0, pool=10.0)
CHAIN_BUDGET_SECONDS = 150


# Circuit breaker: if a provider fails N times in a row, skip it for a cooldown
# window so a dead provider doesn't burn every LLM job in every tick.
CIRCUIT_FAILURE_THRESHOLD = 3
CIRCUIT_COOLDOWN_SECONDS = 1800  # 30 minutes
CIRCUIT_STATE_KEY = "provider_circuit"


def _load_circuit_state(conn) -> dict:
    """Read per-provider failure counts and cooldowns from the settings table."""
    try:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = %s", (CIRCUIT_STATE_KEY,)
        ).fetchone()
        if row and row["value"]:
            return row["value"] if isinstance(row["value"], dict) else json.loads(row["value"])
    except Exception:
        pass
    return {}


def _save_circuit_state(conn, state: dict) -> None:
    """Persist per-provider circuit state so it survives across ticks."""
    try:
        conn.execute(
            """INSERT INTO settings (key, value, updated_at)
               VALUES (%s, %s::jsonb, now())
               ON CONFLICT (key) DO UPDATE
               SET value = %s::jsonb, updated_at = now()""",
            (CIRCUIT_STATE_KEY, json.dumps(state), json.dumps(state)),
        )
    except Exception:
        pass  # circuit state must never kill a job


def _circuit_is_open(state: dict, provider: str) -> bool:
    """True if the provider is currently in cooldown."""
    entry = state.get(provider)
    if not isinstance(entry, dict):
        return False
    failures = int(entry.get("failures", 0))
    cooldown_until = entry.get("cooldown_until")
    if failures < CIRCUIT_FAILURE_THRESHOLD:
        return False
    if not cooldown_until:
        return False
    try:
        return datetime.datetime.now(datetime.UTC) < datetime.datetime.fromisoformat(
            cooldown_until
        )
    except (ValueError, TypeError):
        return False


def _circuit_record_failure(state: dict, provider: str) -> dict:
    """Increment failure count; start cooldown when threshold is reached."""
    entry = dict(state.get(provider, {}))
    failures = int(entry.get("failures", 0)) + 1
    entry["failures"] = failures
    if failures >= CIRCUIT_FAILURE_THRESHOLD:
        entry["cooldown_until"] = (
            datetime.datetime.now(datetime.UTC)
            + datetime.timedelta(seconds=CIRCUIT_COOLDOWN_SECONDS)
        ).isoformat()
    state[provider] = entry
    return state


def _circuit_record_success(state: dict, provider: str) -> dict:
    """Reset failure count on a successful call."""
    entry = state.get(provider)
    if isinstance(entry, dict) and int(entry.get("failures", 0)) > 0:
        entry["failures"] = 0
        entry.pop("cooldown_until", None)
        state[provider] = entry
    return state


QUOTA_SIGNALS = (
    "quota",
    "rate limit",
    "rate-limit",
    "rate-limited",
    "too many requests",
    "insufficient_quota",
)


def _is_quota(status: int, body: str) -> bool:
    """True when a provider rejection means 'try later', not 'wrong request'."""
    if status == 429:
        return True
    low = (body or "").lower()
    return any(sig in low for sig in QUOTA_SIGNALS)


# Provider-side outages (5xx) and timeouts are transient: retry on the next
# tick instead of burning a job attempt on something that will recover.
TRANSIENT_STATUS = frozenset({408, 500, 502, 503, 504})


class TransientError(LLMError):
    """A provider is down or overloaded (5xx); try the next provider instead of parking."""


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
        timeout=HTTP_TIMEOUT,
    )
    if r.status_code != 200:
        if r.status_code in TRANSIENT_STATUS:
            raise TransientError(f"gemini {model} {r.status_code}: {r.text[:200]}")
        if _is_quota(r.status_code, r.text):
            raise QuotaError(f"gemini {model} {r.status_code}: {r.text[:200]}")
        raise LLMError(f"gemini {model} {r.status_code}: {r.text[:200]}")
    data = r.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError) as exc:
        raise LLMError(f"gemini {model}: no text in response") from exc


def _groq(settings: Settings, model: str, prompt: str, max_tokens: int) -> str:
    json_payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }
    r = httpx.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {settings.groq_api_key}"},
        json=json_payload,
        timeout=HTTP_TIMEOUT,
    )
    # Some Groq models reject response_format; retry once without it.
    if r.status_code == 400 and "json" in (r.text or "").lower():
        json_payload.pop("response_format", None)
        r = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.groq_api_key}"},
            json=json_payload,
            timeout=HTTP_TIMEOUT,
        )
    if r.status_code != 200:
        if r.status_code in TRANSIENT_STATUS:
            raise TransientError(f"groq {model} {r.status_code}: {r.text[:200]}")
        if _is_quota(r.status_code, r.text):
            raise QuotaError(f"groq {model} {r.status_code}: {r.text[:200]}")
        raise LLMError(f"groq {model} {r.status_code}: {r.text[:200]}")
    content = r.json()["choices"][0]["message"].get("content") or ""
    if not content.strip():
        raise LLMError(f"groq {model}: empty content")
    return content


def _openrouter(settings: Settings, model: str, prompt: str, max_tokens: int) -> str:
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "HTTP-Referer": "https://github.com/saptadev7/newsroom",
        "X-Title": "newsroom",
    }
    payload: dict = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0.2,
    }

    r = httpx.post(
        url, headers=headers, json={**payload, "response_format": {"type": "json_object"}},
        timeout=HTTP_TIMEOUT,
    )
    # Some free models reject response_format; retry once without it.
    if r.status_code == 400 and "response_format" in r.text.lower():
        r = httpx.post(url, headers=headers, json=payload, timeout=HTTP_TIMEOUT)
    if r.status_code != 200:
        if r.status_code in TRANSIENT_STATUS:
            raise TransientError(f"openrouter {model} {r.status_code}: {r.text[:200]}")
        if _is_quota(r.status_code, r.text):
            raise QuotaError(f"openrouter {model} {r.status_code}: {r.text[:200]}")
        raise LLMError(f"openrouter {model} {r.status_code}: {r.text[:200]}")

    data = r.json()
    choice = (data.get("choices") or [{}])[0]
    content = ((choice.get("message") or {}).get("content") or "").strip()
    # Free reasoning models spend tokens on hidden reasoning first; on length,
    # retry once with a bigger budget so the visible answer can be produced.
    if not content and choice.get("finish_reason") == "length":
        payload["max_tokens"] = min(max(max_tokens * 4, 2000), 8000)
        r = httpx.post(url, headers=headers, json=payload, timeout=HTTP_TIMEOUT)
        if r.status_code == 200:
            choice = (r.json().get("choices") or [{}])[0]
            content = ((choice.get("message") or {}).get("content") or "").strip()
    if not content:
        raise LLMError(f"openrouter {model}: empty content")
    return content


def _openrouter_chain(model_ids: str) -> list[str]:
    """Split a comma/semicolon-separated model string, dedupe while preserving order."""
    parts = [m.strip() for m in model_ids.replace(",", ";").split(";") if m.strip()]
    seen: set[str] = set()
    return [m for m in parts if not (m in seen or seen.add(m))]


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
                  story_id: str | None = None, meta: dict | None = None) -> dict:
    """Ask the task's model for JSON, falling back to the next provider.

    Provider order is taken from the task→model table in settings.  Every
    attempt is recorded in `agent_runs`.  If the entire chain fails, the job
    is parked (caller must check `status` and retry later); nothing is silently
    dropped.

    `meta`, when passed, is filled with the provider and model that actually
    answered, so the row that stores the result does not claim "gemini" for
    work Groq did.
    """
    # Load per-provider circuit state so dead providers aren't retried every tick.
    with connection(settings) as conn:
        circuit_state = _load_circuit_state(conn)

    # choose the model list for this task
    chain: list[tuple[str, str]] = []
    if task == "research":
        chain.append(("gemini", settings.model_research))
        chain.append(("groq", settings.model_groq))
        for model in _openrouter_chain(settings.model_openrouter_research):
            chain.append(("openrouter", model))
    elif task == "verify":
        chain.append(("groq", settings.model_groq))
        chain.append(("gemini", settings.model_research))
        for model in _openrouter_chain(settings.model_openrouter_verify):
            chain.append(("openrouter", model))
    else:
        chain.append(("gemini", settings.model_classify))
        chain.append(("groq", settings.model_groq))
        for model in _openrouter_chain(settings.model_openrouter_classify):
            chain.append(("openrouter", model))

    errors: list[str] = []
    attempts = 0
    quota_hits = 0
    any_quota = False
    deadline = datetime.datetime.now() + datetime.timedelta(seconds=CHAIN_BUDGET_SECONDS)

    # Load per-provider circuit state so a dead provider isn't retried every tick.
    circuit_state = _load_circuit_state(conn)

    for provider, model in chain:
        if datetime.datetime.now() > deadline:
            errors.append("chain budget exhausted")
            break
        if _circuit_is_open(circuit_state, provider):
            errors.append(f"{provider}:circuit_open")
            continue
        attempts += 1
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
            if meta is not None:
                meta["provider"] = provider
                meta["model"] = model
            circuit_state = _circuit_record_success(circuit_state, provider)
            return parsed
        except (LLMError, json.JSONDecodeError, httpx.HTTPError) as exc:
            if isinstance(exc, TransientError):
                # Transient outage: try the next provider, don't park.
                circuit_state = _circuit_record_failure(circuit_state, provider)
                pass
            elif isinstance(exc, QuotaError):
                quota_hits += 1
                any_quota = True
                circuit_state = _circuit_record_failure(circuit_state, provider)
            latency_ms = int((datetime.datetime.now() - start).total_seconds() * 1000)
            errors.append(f"{provider}:{type(exc).__name__}:{exc}"[:150])
            _record(
                settings, task, story_id, provider, model, None, None,
                latency_ms, str(exc)[:500],
            )

    # Persist circuit state so the next tick knows which providers are cooling down.
    with connection(settings) as conn:
        _save_circuit_state(conn, circuit_state)

    # Every provider was rate-limited/quota-exhausted: park, do not burn attempts.
    if attempts and quota_hits == attempts:
        raise QuotaError("; ".join(errors))
    # Some provider hit quota while others failed differently: park anyway, the
    # job will be retried on the next tick when budgets may have reset.
    if attempts and any_quota:
        raise QuotaError("; ".join(errors))
    # All providers exhausted with non-quota errors: raise so the job is retried.
    raise LLMError("; ".join(errors) or "no provider configured")