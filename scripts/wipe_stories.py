import sys

from newsroom.config import get_settings
from newsroom.db import connection

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with connection(get_settings()) as conn:
    conn.execute("TRUNCATE stories CASCADE")
    print("stories cleared")
