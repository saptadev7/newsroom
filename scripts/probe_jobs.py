import sys

from newsroom.config import get_settings
from newsroom.db import connection

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with connection(get_settings()) as conn:
    row = conn.execute("SELECT id, title FROM stories WHERE status = 'discovered' ORDER BY discovered_at DESC LIMIT 1").fetchone()
    print("target story:", row["id"], row["title"][:60])
    print("research jobs pending:", conn.execute("SELECT count(*) AS n FROM jobs WHERE kind = 'research' AND status = 'pending'").fetchone()["n"])
