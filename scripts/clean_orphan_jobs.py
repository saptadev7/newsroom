"""Delete orphaned research jobs whose stories no longer exist."""

from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection

with connection(get_settings(), autocommit=False) as c:
    n = c.execute(
        """DELETE FROM jobs
           WHERE kind = 'research'
             AND status IN ('pending','queued','retry')
             AND NOT EXISTS (
               SELECT 1 FROM stories st WHERE st.id = (jobs.payload->>'story_id')::uuid
             )"""
    ).rowcount
    c.commit()
    print(f"deleted {n} orphan research jobs")
