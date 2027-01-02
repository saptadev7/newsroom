import sys

from newsroom.config import get_settings
from newsroom.db import connection

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

with connection(get_settings()) as c:
    rows = c.execute('''SELECT p.media_id, p.story_id, p.published_at, s.title, d.headline 
                         FROM publications p 
                         JOIN stories s ON s.id = p.story_id
                         JOIN content_drafts d ON d.id = p.draft_id
                         ORDER BY p.published_at DESC LIMIT 5''').fetchall()
    for r in rows:
        print(f'{r["media_id"]} | {r["published_at"]} | {r["title"][:60]} | {r["headline"][:60]}')
