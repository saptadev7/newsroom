import json
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from newsroom.config import get_settings
from newsroom.db import connection

s = get_settings()
with connection(s) as c:
    rows = c.execute(
        """SELECT d.status,d.headline,r.verdict,r.checks,r.feedback
        FROM content_drafts d LEFT JOIN editorial_reviews r ON r.draft_id=d.id
        ORDER BY d.created_at DESC LIMIT 10"""
    ).fetchall()
    for row in rows:
        print("---")
        print("draft=", row["status"], "verdict=", row["verdict"])
        print("headline=", (row["headline"] or "")[:110])
        print("checks=", row["checks"])
        fb = row["feedback"]
        print("feedback=", (json.dumps(fb, ensure_ascii=False) if fb else "")[:280])
    print("=== jobs")
    for r in c.execute(
        "SELECT kind,status,count(*) n FROM jobs GROUP BY kind,status ORDER BY kind,status"
    ).fetchall():
        print(dict(r))
