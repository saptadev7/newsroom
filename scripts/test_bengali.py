"""Smoke-test candidate models on real Bengali output, since free tiers differ
enormously and a model that stalls on Bengali is useless to this project."""

from __future__ import annotations

import re
import sys
import time

import httpx

from newsroom.config import get_settings

PROMPT = (
    "Translate into natural conversational Kolkata Bengali, one sentence only, "
    "no commentary: 'The West Bengal assembly passed a new land bill on Tuesday.'"
)
BENGALI = re.compile(r"[\u0980-\u09FF]")


def ask_openrouter(model: str, key: str) -> None:
    start = time.time()
    try:
        r = httpx.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": PROMPT}],
                "max_tokens": 200,
            },
            timeout=120.0,
        )
    except httpx.HTTPError as exc:
        print(f"{model:<45} ERROR {type(exc).__name__}")
        return
    dt = time.time() - start
    if r.status_code != 200:
        print(f"{model:<45} {r.status_code} {r.text[:110]}")
        return
    data = r.json()
    text = (data.get("choices") or [{}])[0].get("message", {}).get("content") or ""
    ok = bool(BENGALI.search(text))
    usage = data.get("usage", {})
    print(f"{model:<45} {dt:5.1f}s bengali={ok} tok={usage.get('total_tokens')}")
    print(f"    {text.strip()[:180]}")


def main() -> int:
    key = get_settings().openrouter_api_key
    if not key:
        print("OPENROUTER_API_KEY empty")
        return 2
    for model in sys.argv[1:]:
        ask_openrouter(model, key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
