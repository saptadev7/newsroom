import sys

from newsroom.config import get_settings
from newsroom.db import connection

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with connection(get_settings()) as conn:
    for r in conn.execute("SELECT status, count(*) AS n FROM stories GROUP BY status ORDER BY status"):
        print(f"  stories {r['status']:<20} {r['n']}")
    for r in conn.execute("SELECT status, count(*) AS n FROM verification_claims GROUP BY status"):
        print(f"  claims  {r['status']:<20} {r['n']}")
    rep = conn.execute("SELECT story_id, summary_english FROM research_reports LIMIT 1").fetchone()
    if rep:
        print("  sample:", (rep['summary_english'] or '')[:200])
