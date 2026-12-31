"""Default sources seeded on first run.

Edit this list to add or remove sources without touching code.
"""

DEFAULT_SOURCES = [
    {'name': 'BBC World', 'url': 'https://feeds.bbci.co.uk/news/rss.xml', 'kind': 'rss'},
    {'name': 'Google News India', 'url': 'https://news.google.com/rss/search?q=india', 'kind': 'rss'},
]


def seed_sources(conn) -> int:
    created = 0
    for s in DEFAULT_SOURCES:
        row = conn.execute('SELECT id FROM sources WHERE url = %s', (s['url'],)).fetchone()
        if row:
            continue
        conn.execute(
            "INSERT INTO sources (name, url, kind, language) VALUES (%s, %s, %s, 'en')",
            (s['name'], s['url'], s['kind']),
        )
        created += 1
    return created
