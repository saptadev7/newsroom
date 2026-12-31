import sys

from newsroom.config import get_settings
from newsroom.db import connection

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with connection(get_settings()) as conn:
    n = conn.execute("SELECT count(*) AS n FROM stories").fetchone()["n"]
    print("stories:", n)
    rows = conn.execute(
        "SELECT s.title, src.name, s.status FROM stories s "
        "LEFT JOIN sources src ON src.id = s.source_id "
        "ORDER BY s.discovered_at DESC LIMIT 8"
    ).fetchall()
    for r in rows:
        print(f"  [{r['name']}] {r['status']:<10} {r['title'][:70]}")
    dupes = conn.execute(
        "SELECT count(*) AS n FROM (SELECT title_hash FROM stories GROUP BY title_hash HAVING count(*) > 1) t"
    ).fetchone()["n"]
    print("duplicate title groups:", dupes)
