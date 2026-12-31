"""Default sources.

Google News RSS was removed deliberately: its article links are
news.google.com redirect stubs that answer 429 under any real crawl rate, so
research could not reach a publisher. Direct feeds give a real canonical URL,
which the editorial rules require.
"""

DEFAULT_SOURCES = [
    {'name': 'BBC World', 'url': 'https://feeds.bbci.co.uk/news/rss.xml', 'kind': 'rss'},
    {'name': 'BBC South Asia', 'url': 'https://feeds.bbci.co.uk/news/world/asia/rss.xml', 'kind': 'rss'},
    {'name': 'The Hindu National', 'url': 'https://www.thehindu.com/news/national/feeder/default.rss', 'kind': 'rss'},
    {'name': 'Indian Express India', 'url': 'https://indianexpress.com/section/india/feed/', 'kind': 'rss'},
    {'name': 'Al Jazeera', 'url': 'https://www.aljazeera.com/xml/rss/all.xml', 'kind': 'rss'},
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
