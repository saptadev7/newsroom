"""Weekly cleanup of dead jobs.

Removes jobs stuck in 'dead' status older than 7 days.
Run weekly via Windows Task Scheduler.
"""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection


def main(days: int = 7, dry_run: bool = True) -> int:
    settings = get_settings()
    with connection(settings, autocommit=False) as c:
        if dry_run:
            row = c.execute(
                """SELECT count(*) AS n FROM jobs
                   WHERE status = 'dead' AND updated_at < now() - interval %s""",
                (f"{days} days",),
            ).fetchone()
            print(f"Would delete {row['n']} dead jobs older than {days} days")
            return 0

        n = c.execute(
            """DELETE FROM jobs
               WHERE status = 'dead' AND updated_at < now() - interval %s""",
            (f"{days} days",),
        ).rowcount
        c.commit()
        print(f"Deleted {n} dead jobs older than {days} days")
    return 0


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--apply", action="store_true", help="Actually delete (default is dry-run)")
    args = p.parse_args()
    sys.exit(main(args.days, not args.apply))
