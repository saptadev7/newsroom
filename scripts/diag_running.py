from newsroom.config import get_settings
from newsroom.db import connection

s = get_settings()
with connection(s) as c:
    rows = c.execute(
        """SELECT id,kind,status,locked_by,locked_at,run_after,attempts,last_error
           FROM jobs WHERE status='running' ORDER BY locked_at DESC LIMIT 10"""
    ).fetchall()
    for r in rows:
        print(dict(r))
