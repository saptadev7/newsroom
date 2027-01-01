"""Verify an Agent Reach key: free account read, then one capped article read.

Run after putting AGENT_REACH_API_KEY in .env:
    uv run python scripts/check_agent_reach.py [url]

The account read is free and is the only thing the provider recommends doing
during setup, so this never spends money unless you pass a URL.
"""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.agent_reach import _rpc, enabled, markdown_to_text, tool_text
from newsroom.config import get_settings

settings = get_settings()
if not enabled(settings):
    print("AGENT_REACH_API_KEY is empty: Agent Reach is off, research uses plain HTTP.")
    raise SystemExit(0)

print(f"endpoint: {settings.agent_reach_mcp_url}")
print(f"daily cap: {settings.agent_reach_daily_cap}")

try:
    print("account:", tool_text(_rpc(settings, "read", {"target": "account"}))[:600])
except Exception as exc:  # noqa: BLE001
    print(f"account read failed: {type(exc).__name__}: {exc}")
    raise SystemExit(1) from exc

if len(sys.argv) > 1:
    url = sys.argv[1]
    text = markdown_to_text(tool_text(_rpc(settings, "read", {"target": url})))
    print(f"\n{url}\nchars: {len(text)}\n{text[:600]}")
