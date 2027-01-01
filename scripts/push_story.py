"""Run one story through every stage, stopping at the first failure.

    uv run python scripts/push_story.py <story_id|top>
"""

from __future__ import annotations

import sys
import traceback

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection
from newsroom.renderer import run_render
from newsroom.research import run_research
from newsroom.writing import run_review, run_write


def main(which: str) -> int:
    settings = get_settings()
    with connection(settings) as c:
        if which == "top":
            row = c.execute(
                """SELECT id FROM stories
                   WHERE status IN ('discovered','verified') AND relevance_score >= 0.6
                   ORDER BY relevance_score DESC, discovered_at DESC LIMIT 1"""
            ).fetchone()
        else:
            row = {"id": which}
        if not row:
            print("no relevant story to push")
            return 0
        story_id = str(row["id"])

    stages = [
        ("research", lambda conn: run_research(conn, settings, story_id)),
        ("write", lambda conn: run_write(conn, settings, story_id)),
        ("review", lambda conn: run_review(conn, settings, _draft_id(conn, story_id))),
        ("render", lambda conn: run_render(conn, settings, _draft_id(conn, story_id))),
    ]
    if len(sys.argv) > 2 and sys.argv[2] == "finish":
        from newsroom.publisher_telegram import run_publish

        stages = [
            ("render", lambda conn: run_render(conn, settings, _draft_id(conn, story_id))),
            ("publish", lambda conn: run_publish(conn, settings, story_id)),
        ]
    for name, fn in stages:
        try:
            with connection(settings) as conn:
                result = fn(conn)
            print(f"[{name}] {result}")
        except Exception as exc:  # noqa: BLE001 - stop at the failing stage
            print(f"[{name}] FAILED {type(exc).__name__}: {exc}")
            traceback.print_exc()
            return 1
    return 0


def _draft_id(conn, story_id: str) -> str:
    row = conn.execute(
        "SELECT id FROM content_drafts WHERE story_id=%s ORDER BY version DESC LIMIT 1",
        (story_id,),
    ).fetchone()
    if not row:
        raise LookupError(f"no draft for story {story_id}")
    return str(row["id"])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "top"))
