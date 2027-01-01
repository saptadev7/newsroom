"""Probe each provider with one tiny call and print the exact limit message."""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import httpx

from newsroom.config import get_settings

s = get_settings()


def gemini(model: str) -> None:
    r = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        params={"key": s.gemini_api_key},
        json={"contents": [{"parts": [{"text": "Reply: ok"}]}],
              "generationConfig": {"maxOutputTokens": 8}},
        timeout=40.0,
    )
    print(f"gemini {model}: {r.status_code} {r.text[:300]}")


def groq(model: str) -> None:
    r = httpx.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {s.groq_api_key}"},
        json={"model": model, "messages": [{"role": "user", "content": "Reply: ok"}],
              "max_tokens": 8},
        timeout=40.0,
    )
    print(f"groq {model}: {r.status_code} {r.text[:300]}")


def openrouter(model: str) -> None:
    r = httpx.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {s.openrouter_api_key}"},
        json={"model": model, "messages": [{"role": "user", "content": "Reply: ok"}],
              "max_tokens": 8},
        timeout=40.0,
    )
    print(f"openrouter {model}: {r.status_code} {r.text[:220]}")


print("configured models:", s.model_research, "|", s.model_second_opinion, "|", s.model_writing)
gemini("gemini-flash-latest")
gemini("gemini-flash-lite-latest")
groq(s.model_second_opinion)
groq("llama-3.3-70b-versatile")
openrouter("openrouter/free")
