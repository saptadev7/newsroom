"""Which relevant stories are still available to push."""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection

with connection(get_settings()) as c:
    rows = c.execute(
        """SELECT id, status, relevance_score, left(title, 80) AS title
           FROM stories
           WHERE relevance_score >= 0.6 AND status <> 'published'
           ORDER BY relevance_score DESC, discovered_at DESC"""
    ).fetchall()
    print(f"relevant, unpublished: {len(rows)}")
    for r in rows:
        print(f"  {r['relevance_score']:.2f} {r['status']:14} {r['id']}  {r['title']}")
