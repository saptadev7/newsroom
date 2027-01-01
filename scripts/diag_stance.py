import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection

s = get_settings()
with connection(s) as c:
    print("=== all sources ===")
    for r in c.execute("SELECT name, active, url FROM sources ORDER BY active DESC, name").fetchall():
        print(f'{"ACTIVE " if r["active"] else "off    "} {r["name"]:26} {r["url"][:55]}')

    print("\n=== relevance distribution ===")
    for r in c.execute(
        """SELECT
             count(*) FILTER (WHERE relevance_score = 0) AS zero,
             count(*) FILTER (WHERE relevance_score > 0 AND relevance_score < 0.6) AS low,
             count(*) FILTER (WHERE relevance_score >= 0.6) AS passed,
             count(*) AS total
           FROM stories"""
    ).fetchall():
        print(dict(r))

    print("\n=== newest stories with scores ===")
    for r in c.execute(
        """SELECT title, relevance_score, stance_matches, status
           FROM stories ORDER BY discovered_at DESC LIMIT 12"""
    ).fetchall():
        print(f'{r["relevance_score"]:.2f} [{r["status"]:18}] {r["title"][:60]}')
