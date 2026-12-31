
from newsroom.config import get_settings
from newsroom.db import connection

s=get_settings()
with connection(s) as c:
    nsrc = c.execute("UPDATE sources SET active=false WHERE name='The Hindu National'").rowcount
    nst = c.execute("""
        UPDATE stories SET status='archived'
        WHERE source_id = (SELECT id FROM sources WHERE name='The Hindu National')
          AND status NOT IN ('published')
    """).rowcount
    print('source_deactivated=', nsrc, 'stories_archived=', nst)
