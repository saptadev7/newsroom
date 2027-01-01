"""Show queue depth plus when the next due job becomes claimable."""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection


def main() -> int:
    with connection(get_settings()) as c:
        rows = c.execute(
            "SELECT status, count(*) AS n FROM jobs GROUP BY status ORDER BY n DESC"
        ).fetchall()
        print("status      count")
        for r in rows:
            print(f"{r['status']:10} {r['n']:5}")

        due = c.execute(
            """SELECT kind, count(*) AS n FROM jobs
               WHERE status='pending' AND run_after <= now()
               GROUP BY kind ORDER BY n DESC"""
        ).fetchall()
        print("\ndue now by kind:")
        for r in due:
            print(f"  {r['kind']:10} {r['n']}")
        if not due:
            print("  (nothing due)")

        nxt = c.execute(
            """SELECT kind, run_after, now() AS now,
                      extract(epoch FROM (run_after - now()))::int AS wait_s
               FROM jobs WHERE status='pending' ORDER BY run_after LIMIT 5"""
        ).fetchall()
        print("\nnext pending:")
        for r in nxt:
            print(f"  {r['kind']:10} in {r['wait_s']}s at {r['run_after']}")

        stories = c.execute(
            "SELECT status, count(*) AS n FROM stories GROUP BY status ORDER BY n DESC"
        ).fetchall()
        print("\nstories:")
        for r in stories:
            print(f"  {r['status']:20} {r['n']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
