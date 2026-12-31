
from newsroom.config import get_settings
from newsroom.db import connection

s=get_settings()
with connection(s) as c:
    # clean up test debris from my bad test run
    n = c.execute("UPDATE jobs SET status='pending', locked_by=NULL, locked_at=NULL WHERE locked_by IN ('worker-dead','worker-a','worker-b') AND dedupe_key LIKE 'test-%'").rowcount
    print('cleaned', n)
