"""One-time sweep: archive every off-topic story that isn't published yet,
and delete their pending jobs so the queue stops retrying avalanches."""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection
from newsroom.stance import archive_if_irrelevant


def main(dry_run: bool = True) -> int:
    settings = get_settings()
    with connection(settings, autocommit=False) as c:
        stories = c.execute(
            """SELECT id, status, relevance_score, title
               FROM stories WHERE status <> 'published'
               ORDER BY relevance_score DESC NULLS LAST"""
        ).fetchall()

        archived: list[tuple[str, str, str]] = []  # id, title, score
        jobs_deleted = 0
        for r in stories:
            sid = r["id"]
            score = archive_if_irrelevant(c, sid)
            if score is None:  # passes filter
                continue
            deleted = c.execute(
                "DELETE FROM jobs WHERE payload->>'story_id' = %s AND status IN ('pending','queued','retry','running')",
                (str(sid),),
            ).rowcount
            jobs_deleted += deleted or 0
            row = c.execute("SELECT title FROM stories WHERE id = %s", (sid,)).fetchone()
            archived.append((str(sid)[:8], str(row["title"] or "")[:60], f"{score:.2f}"))

        print(f"would archive {len(archived)} stories, delete {jobs_deleted} jobs" if dry_run else
              f"archived {len(archived)} stories, deleted {jobs_deleted} jobs")
        for sid, title, sc in archived[:25]:
            print(f"  {sc:>4} {sid}  {title}")
        if len(archived) > 25:
            print(f"  ...and {len(archived) - 25} more")

        if not dry_run:
            c.commit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--apply" not in sys.argv))
