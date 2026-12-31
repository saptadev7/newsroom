from newsroom.config import get_settings
from newsroom.db import connection, requeue_stale

s = get_settings()
with connection(s) as c:
    n = requeue_stale(c, s.job_lease_seconds)
    print("requeued=", n)
    rows = c.execute(
        "SELECT status, count(*) n FROM jobs WHERE kind='research' GROUP BY status ORDER BY status"
    ).fetchall()
    for r in rows:
        print(dict(r))
