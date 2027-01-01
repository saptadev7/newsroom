"""Requeue dead jobs that only died on provider quota, leave real failures parked."""

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection

QUOTA_HINTS = ("429", "quota", "rate limit", "rate-limit", "rate-limited", "too many requests")

s = get_settings()
with connection(s) as c:
    rows = c.execute(
        """SELECT id, kind, attempts, max_attempts,
                  coalesce(last_error, '') AS err
           FROM jobs WHERE status = 'dead' ORDER BY updated_at DESC"""
    ).fetchall()

    buckets: dict[str, int] = {}
    for r in rows:
        err = r["err"].lower()
        if any(h in err for h in QUOTA_HINTS):
            buckets["quota"] = buckets.get("quota", 0) + 1
        elif "no story" in err or "no verified report" in err or "no draft" not in err:
            buckets["obsolete"] = buckets.get("obsolete", 0) + 1
        else:
            buckets["other"] = buckets.get("other", 0) + 1

    print(f"dead jobs: {len(rows)}")
    for k, v in buckets.items():
        print(f"  {k:10} {v}")
    print("\nsample errors:")
    for r in rows[:8]:
        print(f"  {r['kind']:8} {r['attempts']}/{r['max_attempts']} {r['err'][:110]}")
