
from newsroom.config import get_settings
from newsroom.db import connection

s = get_settings()
with connection(s) as c:
    cols = [r['column_name'] for r in c.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name='agent_runs' ORDER BY ordinal_position"
    ).fetchall()]
    n = c.execute('SELECT count(*) AS n FROM agent_runs').fetchone()['n']
    print('cols=', cols)
    print('count=', n)
    for r in c.execute("SELECT kind,status,count(*) AS n FROM jobs GROUP BY kind,status ORDER BY kind,status").fetchall():
        print('job', dict(r))
