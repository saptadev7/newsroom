import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import httpx

from newsroom.config import get_settings

settings = get_settings()
key = settings.openrouter_api_key
candidates = [
    "nvidia/nemotron-3.5-super-vl:free",
    "~recursive/flint-latest:free",
    "prime-intellect/intellect-4:free",
    "openrouter/free",
    "liquid/lfm-3-1.7b:free",
    "scaledown/toolcall:free",
]

prompt = 'Reply in JSON only: {"ok": true, "city": "Kolkata"}'

for model in candidates:
    try:
        r = httpx.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 600,
            },
            timeout=120,
        )
        if r.status_code != 200:
            print(f"{model:40} HTTP {r.status_code}: {r.text[:120]}")
            continue
        data = r.json()
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        content = (msg.get("content") or "").strip()
        reasoning = (msg.get("reasoning") or "")[:60]
        print(f"{model:40} finish={choice.get('finish_reason')} content={content[:100]!r} reasoning={reasoning!r}")
    except Exception as exc:  # noqa: BLE001
        print(f"{model:40} ERR {type(exc).__name__}: {exc}")
