from newsroom.config import get_settings
from newsroom.llm import _openrouter

s = get_settings()

models = [
    ("research", s.model_openrouter_research),
    ("verify", s.model_openrouter_verify),
    ("classify", s.model_openrouter_classify),
]

for label, model in models:
    try:
        r = _openrouter(s, model, "Reply with JSON only: {\"ok\": true}", 100)
        print(f"{label} model OK: {model} -> {r}")
    except Exception as e:
        print(f"{label} model FAILED: {model} -> {str(e)[:200]}")
