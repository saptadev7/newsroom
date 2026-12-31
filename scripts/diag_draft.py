import json
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from newsroom.config import get_settings
from newsroom.db import connection

s = get_settings()
with connection(s) as c:
    d = c.execute(
        """SELECT d.id,d.story_id,d.headline,d.dek,d.status,d.body_paragraphs
               FROM content_drafts d ORDER BY d.created_at DESC LIMIT 1"""
    ).fetchone()
    print("headline=", d["headline"])
    print("status=", d["status"])
    print("dek=", (d["dek"] or "")[:160])
    body = d["body_paragraphs"]
    if isinstance(body, str):
        body = json.loads(body)
    for i, p in enumerate(body[:2]):
        print(f"p{i}=", str(p)[:160])
    r = c.execute(
        "SELECT verdict, feedback, checks FROM editorial_reviews WHERE draft_id=%s ORDER BY created_at DESC LIMIT 1",
        (d["id"],),
    ).fetchone()
    print("verdict=", r["verdict"])
    print("checks=", r["checks"])
    st = c.execute("SELECT status FROM stories WHERE id=%s", (d["story_id"],)).fetchone()["status"]
    print("story_status=", st)
