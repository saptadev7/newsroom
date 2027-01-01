"""Who holds the leases, and for how long."""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection


def main() -> int:
    with connection(get_settings()) as c:
        rows = c.execute(
            """SELECT coalesce(locked_by,'(none)') AS worker,
                      date_trunc('minute', locked_at) AS at,
                      count(*) AS n,
                      max(extract(epoch FROM (now() - locked_at))::int) AS age_s
               FROM jobs WHERE status='running'
               GROUP BY 1,2 ORDER BY 2 DESC LIMIT 20"""
        ).fetchall()
        for r in rows:
            print(f"{r['worker']:24} {r['at']} n={r['n']:3} age={r['age_s']}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
