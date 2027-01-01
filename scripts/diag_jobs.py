from newsroom.config import get_settings
from newsroom.db import connection

s = get_settings()
with connection(s) as c:
    print("=== jobs by kind/status ===")
    for r in c.execute(
        "SELECT kind, status, count(*) n FROM jobs GROUP BY kind, status ORDER BY kind, status"
    ).fetchall():
        print(dict(r))
    print("\n=== pending jobs ===")
    for r in c.execute(
        "SELECT id, kind, payload, run_after, attempts, max_attempts, locked_by FROM jobs WHERE status='pending' ORDER BY created_at DESC LIMIT 10"
    ).fetchall():
        print(dict(r))
    print("\n=== running jobs ===")
    for r in c.execute(
        "SELECT id, kind, payload, locked_by, locked_at FROM jobs WHERE status='running' ORDER BY locked_at DESC LIMIT 10"
    ).fetchall():
        print(dict(r))
