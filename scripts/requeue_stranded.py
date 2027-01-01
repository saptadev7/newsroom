from newsroom.config import get_settings
from newsroom.db import connection

s = get_settings()
with connection(s) as c:
    # Requeue orphaned running jobs (no tick is currently active, so these are stranded)
    n = c.execute(
        """
        UPDATE jobs SET status = 'pending', locked_by = NULL, locked_at = NULL, updated_at = now()
        WHERE status = 'running'
          AND locked_at < now() - interval '30 seconds'
        RETURNING id
        """
    ).rowcount
    print(f"requeued {n} stranded running jobs")
