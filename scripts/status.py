"""Print the live state of the queue, workers, stories and approvals."""

from __future__ import annotations

import sys

from newsroom.config import get_settings
from newsroom.db import connection


def main() -> int:
    settings = get_settings()
    with connection(settings) as conn:
        hb = conn.execute(
            "SELECT worker, last_seen, note FROM heartbeat ORDER BY last_seen DESC LIMIT 5"
        ).fetchall()
        jobs = conn.execute("SELECT status, count(*) AS n FROM jobs GROUP BY status").fetchall()
        recent_jobs = conn.execute(
            """
            SELECT kind, status, attempts, last_error
            FROM jobs ORDER BY created_at DESC LIMIT 5
            """
        ).fetchall()
        stories = conn.execute(
            """
            SELECT status, count(*) AS n FROM stories
            WHERE merged_into IS NULL GROUP BY status ORDER BY status
            """
        ).fetchall()
        approvals = conn.execute(
            """
            SELECT a.decision, a.decided_by, a.created_at, s.title
            FROM approvals a JOIN stories s ON s.id = a.story_id
            ORDER BY a.created_at DESC LIMIT 5
            """
        ).fetchall()

    print("workers:")
    for row in hb:
        print(f"  {row['worker']:<40} {row['last_seen']:%Y-%m-%d %H:%M:%S}Z  {row['note']}")
    print("jobs by status:", {r["status"]: r["n"] for r in jobs} or "none")
    print("stories by status:", {r["status"]: r["n"] for r in stories} or "none")
    print("recent approvals:")
    for row in approvals:
        print(
            f"  {row['decision']:<9} {row['decided_by']:<10} "
            f"{row['created_at']:%Y-%m-%d %H:%M}  {row['title'][:46]}"
        )
    print("recent jobs:")
    for row in recent_jobs:
        print(
            f"  {row['kind']:<18} {row['status']:<8} attempts={row['attempts']}  "
            f"{row['last_error'] or ''}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
