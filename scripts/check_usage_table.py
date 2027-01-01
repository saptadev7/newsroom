"""Confirm the Agent Reach audit table exists and show today's spend."""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection

with connection(get_settings()) as c:
    rows = c.execute(
        "SELECT version FROM schema_migrations ORDER BY version"
    ).fetchall()
    print("migrations:", [r["version"] for r in rows])
    today = c.execute(
        """SELECT count(*) AS n FROM agent_reach_usage
           WHERE created_at >= date_trunc('day', now())"""
    ).fetchone()["n"]
    print(f"agent_reach_usage rows today: {today}")
