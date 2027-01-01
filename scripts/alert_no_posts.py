"""Alert if no cards published in the last 24 hours.

Run as a scheduled job (Windows task / cron) to catch silent failures:
expired keys, quota exhaustion, DB down, etc.

Usage:
    uv run python scripts/alert_no_posts.py [--webhook-url URL]
"""

from __future__ import annotations

import argparse
import sys

import httpx

from newsroom.config import get_settings
from newsroom.db import connection


def main(webhook_url: str | None = None) -> int:
    settings = get_settings()
    with connection(settings) as c:
        row = c.execute(
            """SELECT count(*) AS n, max(published_at) AS last
               FROM publications
               WHERE published_at >= now() - interval '24 hours'"""
        ).fetchone()

    count = row["n"] or 0
    last = row["last"]

    if count == 0:
        msg = (
            "⚠️ <b>Hindu Watch: No posts in 24h</b>\n"
            "Pipeline may be stuck (quota, keys, DB, scheduler).\n"
            f"Last publish: {last or 'never'}"
        )
        print(msg)
        if webhook_url:
            try:
                httpx.post(webhook_url, json={"text": msg}, timeout=10)
            except Exception:
                pass
        return 1

    print(f"OK: {count} posts in last 24h, last at {last}")
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--webhook-url", help="Optional webhook for alert (Slack/Discord/Telegram)")
    args = p.parse_args()
    sys.exit(main(args.webhook_url))
