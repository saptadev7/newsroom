from newsroom.config import get_settings
from newsroom.db import connection, migrate
from newsroom.default_sources import DEFAULT_SOURCES, seed_sources

s = get_settings()
migrate(s)
new_urls = {x['url'] for x in DEFAULT_SOURCES}
with connection(s) as conn:
    # Deactivate old sources no longer in the default list
    deactivated = conn.execute(
        """UPDATE sources SET active = false WHERE url <> ALL(%s) AND active = true""",
        (list(new_urls),),
    ).rowcount
    print("deactivated:", deactivated)
    created = seed_sources(conn)
    print("seeded:", created)
    for r in conn.execute("SELECT name, url, active FROM sources ORDER BY name").fetchall():
        print(r["name"], "|", r["url"][:60], "| active=", r["active"])
