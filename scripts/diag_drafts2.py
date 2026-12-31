import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from newsroom.config import get_settings
from newsroom.db import connection

s = get_settings()
with connection(s) as c:
    rows = c.execute(
        """SELECT d.id,d.version,d.status,d.headline,d.created_at
        FROM content_drafts d ORDER BY d.created_at DESC LIMIT 10"""
    ).fetchall()
    for r in rows:
        print(r["status"], "|", str(r["headline"])[:90])
    print("--- jobs ---")
    for r in c.execute(
        "SELECT kind,status,count(*) n FROM jobs GROUP BY kind,status ORDER BY kind,status"
    ).fetchall():
        print(dict(r))
