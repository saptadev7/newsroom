
from newsroom.config import get_settings
from newsroom.db import connection

s=get_settings()
with connection(s) as c:
    n = c.execute("""
        UPDATE jobs SET status='dead', last_error='orphan:story_missing', locked_by=NULL, locked_at=NULL
        WHERE kind='research' AND status='pending'
          AND NOT EXISTS (SELECT 1 FROM stories st WHERE st.id = (payload->>'story_id')::uuid)
    """).rowcount
    print('dead=', n)
