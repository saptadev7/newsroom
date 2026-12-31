
from newsroom.config import get_settings
from newsroom.db import connection

s=get_settings()
with connection(s) as c:
    # dead-letter orphan research jobs whose story no longer exists
    n = c.execute("""
        UPDATE jobs SET status='dead_letter', last_error='orphan:story_missing', locked_by=NULL, locked_at=NULL
        WHERE kind='research' AND status IN ('pending','running')
          AND NOT EXISTS (SELECT 1 FROM stories st WHERE st.id = (payload->>'story_id')::uuid)
    """).rowcount
    print('dead_lettered_orphans=', n)
