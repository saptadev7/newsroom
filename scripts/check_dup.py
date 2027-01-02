from newsroom.config import get_settings
from newsroom.db import connection

with connection(get_settings()) as c:
    rows = c.execute('''SELECT id, title, title_hash, relevance_score, status, discovered_at 
                         FROM stories 
                         WHERE title ILIKE '%hanuman%' OR title ILIKE '%bhajan%' OR title ILIKE '%karnataka%'
                         ORDER BY discovered_at DESC LIMIT 10''').fetchall()
    for r in rows:
        print(f'{str(r["id"])[:8]} | {str(r["title_hash"])[:12]} | {r["relevance_score"]} | {r["status"]:16} | {str(r["title"])[:80]}')
