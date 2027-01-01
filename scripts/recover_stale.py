"""Move jobs stranded at status 'running' back into the claimable queue.

Used after a tick is killed mid-run so its leases don't strand work until the
stale-lease window elapses. Idempotent and safe to run any time.
"""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection


def main(minutes: int = 5) -> int:
    settings = get_settings()
    with connection(settings, autocommit=False) as c:
        n = c.execute(
            """UPDATE jobs SET status='pending', locked_by=NULL, locked_at=NULL,
               run_after=now(), updated_at=now()
            WHERE status='running' AND locked_at < now() - make_interval(mins => %s)
            RETURNING id""",
            (minutes,),
        ).rowcount
        c.commit()
        print(f"recovered {n} stale running jobs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 5))
