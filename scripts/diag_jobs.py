import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection

s = get_settings()
with connection(s) as c:
    print("=== jobs by status ===")
    for r in c.execute(
        "SELECT status, count(*) AS n FROM jobs GROUP BY status ORDER BY n DESC"
    ).fetchall():
        print(f'  {r["status"]:10} {r["n"]}')

    print("\n=== queued jobs by kind ===")
    for r in c.execute(
        "SELECT kind, count(*) AS n FROM jobs WHERE status='queued' GROUP BY kind ORDER BY n DESC"
    ).fetchall():
        print(f'  {r["kind"]:10} {r["n"]}')

    print("\n=== orphan jobs (story no longer exists) ===")
    rows = c.execute(
        """SELECT j.id, j.kind, j.status, j.payload->>'story_id' AS sid
           FROM jobs j
           WHERE j.kind IN ('research','write','review','render','publish')
             AND j.status IN ('queued','retry')
             AND NOT EXISTS (
               SELECT 1 FROM stories s WHERE s.id = (j.payload->>'story_id')::uuid
             )"""
    ).fetchall()
    for r in rows[:10]:
        print(f'  {r["kind"]:8} {r["status"]:8} {r["sid"]}')
    print(f"  total orphans: {len(rows)}")

    print("\n=== stories by status ===")
    for r in c.execute(
        "SELECT status, count(*) AS n FROM stories GROUP BY status ORDER BY n DESC"
    ).fetchall():
        print(f'  {r["status"]:20} {r["n"]}')
