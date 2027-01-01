"""Housekeeping for the job queue.

Dead jobs die for three different reasons and deserve three different fates:
a provider quota hit is transient (requeue it), a deleted story is permanent
(delete the row), and a genuinely broken article stays parked as history.
"""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection

QUOTA_HINTS = ("429", "quota", "rate limit", "rate-limit", "rate-limited", "too many requests")
STORY_KINDS = ("research", "write", "review", "render", "publish")


def main(apply: bool) -> int:
    s = get_settings()
    with connection(s) as c:
        dead = c.execute(
            """SELECT id, kind, coalesce(last_error,'') AS err, payload
               FROM jobs WHERE status='dead'"""
        ).fetchall()

        requeue: list = []
        drop: list = []
        keep: list = []
        for r in dead:
            err = r["err"].lower()
            sid = (r["payload"] or {}).get("story_id")
            exists = True
            if r["kind"] in STORY_KINDS and sid:
                exists = bool(
                    c.execute("SELECT 1 AS x FROM stories WHERE id=%s", (sid,)).fetchone()
                )
            if not exists:
                drop.append(r)
            elif any(h in err for h in QUOTA_HINTS):
                requeue.append(r)
            else:
                keep.append(r)

        print(f"dead={len(dead)} requeue={len(requeue)} drop={len(drop)} keep={len(keep)}")
        if not apply:
            print("(dry run: pass --apply to write)")
            return 0

        if requeue:
            ids = [r["id"] for r in requeue]
            c.execute(
                """UPDATE jobs SET status='pending', attempts=0, locked_by=NULL,
                       locked_at=NULL, run_after=now(), updated_at=now()
                   WHERE id = ANY(%s)""",
                (ids,),
            )
        if drop:
            ids = [r["id"] for r in drop]
            c.execute("DELETE FROM jobs WHERE id = ANY(%s)", (ids,))

        print(f"requeued {len(requeue)}, deleted {len(drop)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--apply" in sys.argv))
