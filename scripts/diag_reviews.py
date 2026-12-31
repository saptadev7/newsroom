import json
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from newsroom.config import get_settings
from newsroom.db import connection

s = get_settings()
with connection(s) as c:
    rows = c.execute(
        """SELECT d.headline,d.status,d.version,r.verdict,r.checks,r.feedback
        FROM content_drafts d JOIN editorial_reviews r ON r.draft_id=d.id
        ORDER BY d.created_at DESC LIMIT 5"""
    ).fetchall()
    for row in rows:
        print("---")
        print("v=", row["version"], "draft=", row["status"], "verdict=", row["verdict"])
        print("headline=", row["headline"][:120])
        print("checks=", row["checks"])
        fb = row["feedback"]
        print("feedback=", (json.dumps(fb, ensure_ascii=False) if not isinstance(fb, str) else fb)[:300])
