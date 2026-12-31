from newsroom.config import get_settings
from newsroom.db import connection

s = get_settings()
with connection(s) as c:
    rows = c.execute(
        """SELECT id,kind,status,payload->>'story_id' as sid,last_error
        FROM jobs WHERE kind='research' AND status IN ('pending','running') LIMIT 5"""
    ).fetchall()
    for r in rows:
        sid = r["sid"]
        exists = c.execute("SELECT 1 FROM stories WHERE id=%s", (sid,)).fetchone() if sid else None
        print("sid=", sid, "exists=", bool(exists), "status=", r["status"], "err=", (r["last_error"] or "")[:60])
