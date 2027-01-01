"""Show every draft that already has a research report, and how far it got."""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection

with connection(get_settings()) as c:
    rows = c.execute(
        """SELECT s.id AS story_id, s.title, s.status AS story_status, s.relevance_score,
                  d.id AS draft_id, d.version, d.status AS draft_status,
                  left(d.headline, 60) AS headline,
                  (SELECT count(*) FROM research_reports r WHERE r.story_id = s.id) AS reports,
                  (SELECT count(*) FROM editorial_reviews er WHERE er.draft_id = d.id) AS reviews,
                  (SELECT count(*) FROM generated_images g WHERE g.draft_id = d.id
                     AND g.status = 'passed') AS images,
                  (SELECT count(*) FROM publications p WHERE p.draft_id = d.id) AS pubs
           FROM stories s
           JOIN content_drafts d ON d.story_id = s.id
           ORDER BY (SELECT count(*) FROM generated_images g
                     WHERE g.draft_id = d.id AND g.status='passed') DESC,
                    reviews DESC, d.created_at DESC
           LIMIT 15"""
    ).fetchall()

    print(f"{'story':10} {'draft':8} {'reports':>7} {'rev':>3} {'img':>3} {'pub':>3}  status")
    for r in rows:
        print(
            f"{str(r['story_id'])[:8]:10} {str(r['draft_id'])[:8]:8} "
            f"{r['reports']:>7} {r['reviews']:>3} {r['images']:>3} {r['pubs']:>3}  "
            f"{r['story_status']:16} {r['draft_status']:12} {r['headline']}"
        )
