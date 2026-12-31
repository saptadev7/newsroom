"""Live check that a provider key works, and what it can actually call.

Free-tier model IDs move. Run this before trusting a model name in config:
    uv run python scripts/check_models.py gemini
    uv run python scripts/check_models.py openrouter
    uv run python scripts/check_models.py groq
"""

from __future__ import annotations

import json
import sys

import httpx

from newsroom.config import get_settings

TIMEOUT = 180.0


def check_gemini(key: str) -> int:
    with httpx.Client(timeout=TIMEOUT) as client:
        listed = client.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            params={"key": key, "pageSize": 200},
        )
        if listed.status_code != 200:
            print("list failed:", listed.status_code, listed.text[:300])
            return 1
        models = [
            m["name"].split("/")[-1]
            for m in listed.json().get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
        ]
        flash = sorted(m for m in models if "flash" in m and "image" not in m and "tts" not in m)
        pro = sorted(m for m in models if "pro" in m and "image" not in m)
        print("generateContent models:", len(models))
        print("flash:", flash[-6:])
        print("pro:", pro[-4:])

        # Try the plausible free-tier candidates rather than trusting one name.
        candidates = [
            "gemini-flash-latest",
            "gemini-3.8-flash",
            "gemini-flash-lite-latest",
            "gemini-pro-latest",
        ]
        for model in candidates:
            if model not in models:
                print("skip (not offered):", model)
                continue
            try:
                call = client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    params={"key": key},
                    json={
                        "contents": [{"parts": [{"text": "Reply with exactly: ok"}]}],
                        "generationConfig": {"maxOutputTokens": 20},
                    },
                )
            except httpx.HTTPError as exc:
                print("call", model, "failed:", type(exc).__name__)
                continue
            print("call", model, call.status_code)
            if call.status_code == 200:
                data = call.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                print("reply:", text[:60])
                print("usage:", data.get("usageMetadata", {}))
                return 0
            detail = call.text[:200].replace("\n", " ")
            print("  ->", detail)
        return 1


def check_openrouter(key: str) -> int:
    with httpx.Client(timeout=TIMEOUT) as client:
        r = client.get(
            "https://openrouter.ai/api/v1/models",
            headers={"Authorization": f"Bearer {key}"},
        )
        if r.status_code != 200:
            print("list failed:", r.status_code, r.text[:300])
            return 1
        models = r.json().get("data", [])
        free = [m["id"] for m in models if m.get("id", "").endswith(":free")]
        print("models:", len(models), "free:", len(free))
        print("free sample:", free[:12])
        return 0


def check_groq(key: str) -> int:
    with httpx.Client(timeout=TIMEOUT) as client:
        r = client.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {key}"},
        )
        if r.status_code != 200:
            print("list failed:", r.status_code, r.text[:300])
            return 1
        print("models:", [m["id"] for m in r.json().get("data", [])][:12])
        return 0


def main() -> int:
    which = (sys.argv[1] if len(sys.argv) > 1 else "gemini").lower()
    s = get_settings()
    if which == "gemini":
        if not s.gemini_api_key:
            print("GEMINI_API_KEY is empty")
            return 2
        return check_gemini(s.gemini_api_key)
    if which == "openrouter":
        if not s.openrouter_api_key:
            print("OPENROUTER_API_KEY is empty")
            return 2
        return check_openrouter(s.openrouter_api_key)
    if which == "groq":
        if not s.groq_api_key:
            print("GROQ_API_KEY is empty")
            return 2
        return check_groq(s.groq_api_key)
    print(json.dumps({"error": f"unknown provider {which!r}"}))
    return 2


if __name__ == "__main__":
    sys.exit(main())
