"""Publish the most complete unpublished draft, end to end, right now."""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection
from newsroom.publisher_telegram import run_publish

STORY = sys.argv[1] if len(sys.argv) > 1 else None

settings = get_settings()
with connection(settings) as c:
    if STORY:
        story_id = STORY
    else:
        row = c.execute(
            """SELECT s.id FROM stories s
               JOIN content_drafts d ON d.story_id = s.id AND d.status = 'approved'
               JOIN generated_images g ON g.draft_id = d.id AND g.status = 'passed'
               WHERE NOT EXISTS (SELECT 1 FROM publications p WHERE p.draft_id = d.id)
               ORDER BY g.created_at DESC LIMIT 1"""
        ).fetchone()
        if not row:
            print("nothing ready to publish")
            raise SystemExit(0)
        story_id = row["id"]

    print(f"publishing story {story_id}")
    print(run_publish(c, settings, story_id))
