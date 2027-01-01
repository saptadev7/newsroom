"""Check relevance scores for published/publishable stories."""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection

with connection(get_settings()) as c:
    print("=== published ===")
    for r in c.execute(
        """SELECT s.id, s.status, s.relevance_score, left(s.title, 70) AS title,
                  p.media_id, p.published_at
           FROM publications p JOIN stories s ON s.id = p.story_id
           ORDER BY p.published_at DESC LIMIT 10"""
    ).fetchall():
        print(f"  {r['relevance_score']}  media={r['media_id']}  {r['title']}")

    print("\n=== stories with drafts, by relevance ===")
    for r in c.execute(
        """SELECT s.id, s.status, s.relevance_score, left(s.title, 60) AS title,
                  count(d.id) AS drafts
           FROM stories s JOIN content_drafts d ON d.story_id = s.id
           GROUP BY s.id ORDER BY s.relevance_score DESC NULLS LAST LIMIT 15"""
    ).fetchall():
        print(f"  {str(r['relevance_score'])[:5]:>5} {r['status']:16} {r['title']}")

    print("\n=== top relevance overall (not archived) ===")
    for r in c.execute(
        """SELECT id, status, relevance_score, left(title, 60) AS title
           FROM stories WHERE status <> 'archived'
           ORDER BY relevance_score DESC NULLS LAST LIMIT 10"""
    ).fetchall():
        print(f"  {str(r['relevance_score'])[:5]:>5} {r['status']:16} {r['title']}")
