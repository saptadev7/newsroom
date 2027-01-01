from newsroom.config import get_settings
from newsroom.llm import _openrouter

s = get_settings()

models = [
    "nvidia/nemotron-3.5-lightning:free",
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
    "z-ai/glm-5.3:free",
    "scaledown/toolcall:free",
    "particle-ai/particle-1:free",
    "~recursive/flint-latest:free",
    "recursive/flint-v1.1:free",
]

for model in models:
    try:
        r = _openrouter(s, model, "Reply with JSON only: {\"ok\": true}", 100)
        print(f"OK: {model} -> {r[:80]}")
    except Exception as e:
        print(f"FAILED: {model} -> {str(e)[:100]}")
