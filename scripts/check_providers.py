"""Prove every configured provider answers on the free tier, with real Bengali.

Model IDs on free tiers change without notice (gemini-2.5-pro is already gone),
so this is the check to run before trusting any name in config:

    uv run python scripts/check_providers.py
"""

from __future__ import annotations

import sys
import time

import httpx

from newsroom.config import get_settings

# Bengali in a Windows console needs UTF-8 explicitly (cp1252 raises UnicodeEncodeError).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROMPT = (
    "Translate into natural, conversational Kolkata Bengali. Reply with the "
    "sentence only, no commentary: 'The West Bengal assembly passed a new land "
    "bill on Tuesday.'"
)


def _timed(fn, *args, **kwargs):
    start = time.time()
    try:
        out = fn(*args, **kwargs)
    except httpx.HTTPError as exc:
        return None, time.time() - start, type(exc).__name__
    return out, time.time() - start, None


def gemini(key: str, model: str) -> str:
    r = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        params={"key": key},
        json={
            "contents": [{"parts": [{"text": PROMPT}]}],
            "generationConfig": {"maxOutputTokens": 300},
        },
        timeout=120.0,
    )
    r.raise_for_status()
    data = r.json()
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()


def openai_compatible(base: str, key: str, model: str) -> str:
    r = httpx.post(
        f"{base}/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={"model": model, "messages": [{"role": "user", "content": PROMPT}], "max_tokens": 400},
        timeout=120.0,
    )
    r.raise_for_status()
    return (r.json()["choices"][0]["message"].get("content") or "").strip()


def report(name: str, model: str, fn, *args) -> bool:
    text, dt, err = _timed(fn, *args)
    if err:
        print(f"{name:<12} {model:<34} ERROR {err}")
        return False
    bengali = any("\u0980" <= ch <= "\u09ff" for ch in text)
    print(f"{name:<12} {model:<34} {dt:5.1f}s bengali={bengali} chars={len(text)}")
    print(f"             {text[:160]}")
    return bengali


def main() -> int:
    s = get_settings()
    ok = 0
    if s.gemini_api_key:
        for model in ("gemini-flash-lite-latest", "gemini-flash-latest"):
            if report("gemini", model, gemini, s.gemini_api_key, model):
                ok += 1
                break
    if s.groq_api_key:
        for model in ("openai/gpt-oss-120b", "qwen/qwen3.8-27b"):
            if report("groq", model, openai_compatible,
                      "https://api.groq.com/openai/v1", s.groq_api_key, model):
                ok += 1
                break
    if s.openrouter_api_key:
        for model in ("nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",):
            if report("openrouter", model, openai_compatible,
                      "https://openrouter.ai/api/v1", s.openrouter_api_key, model):
                ok += 1
                break
    print(f"\nproviders answering in Bengali: {ok}/3")
    return 0 if ok >= 1 else 1


if __name__ == "__main__":
    sys.exit(main())
