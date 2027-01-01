"""Move jobs stranded at status 'queued' back into the claimable queue.

`claim_jobs` only claims status='pending'. An earlier version of the quota
parker wrote 'queued', so those jobs were never looked at again. This repairs
them; it is idempotent and safe to run any time.
"""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection


def main(apply: bool) -> int:
    settings = get_settings()
    with connection(settings) as c:
        n = c.execute("SELECT count(*) AS n FROM jobs WHERE status='queued'").fetchone()["n"]
        print(f"jobs stranded at 'queued': {n}")
        if not n:
            return 0
        if not apply:
            print("(dry run: pass --apply to write)")
            return 0
        c.execute(
            """UPDATE jobs SET status='pending', locked_by=NULL, locked_at=NULL,
                   run_after=now(), updated_at=now()
               WHERE status='queued'"""
        )
        print(f"reparked {n} jobs as pending")
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--apply" in sys.argv))
