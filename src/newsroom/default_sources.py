"""Default sources seeded on first run.

Hindu watcher frame: direct RSS feeds only (no Google News stubs), prioritising
outlets whose editorial line already aligns. Bengali sources included because the
newsroom's published language is Bengali.
"""

DEFAULT_SOURCES = [
    {'name': 'Organiser', 'url': 'https://organiser.org/feed/', 'kind': 'rss', 'language': 'en'},
    {'name': 'OpIndia', 'url': 'https://www.opindia.com/feed/', 'kind': 'rss', 'language': 'en'},
    {'name': 'HinduPost', 'url': 'https://hindupost.in/feed/', 'kind': 'rss', 'language': 'en'},
    {'name': 'PGurus', 'url': 'https://pgurus.com/feed', 'kind': 'rss', 'language': 'en'},
    {'name': 'Republic World India', 'url': 'https://www.republicworld.com/rss/india.xml', 'kind': 'rss', 'language': 'en'},
    {'name': 'News18 India', 'url': 'https://www.news18.com/rss/india.xml', 'kind': 'rss', 'language': 'en'},
    {'name': 'Amar Ujala India', 'url': 'https://www.amarujala.com/rss/india-news.xml', 'kind': 'rss', 'language': 'en'},
    {'name': 'Times of India', 'url': 'https://timesofindia.indiatimes.com/rssfeedstopstories.cms', 'kind': 'rss', 'language': 'en'},
    {'name': 'Hindustan Times India', 'url': 'https://www.hindustantimes.com/feeds/rss/india-news/rssfeed.xml', 'kind': 'rss', 'language': 'en'},
    {'name': 'Sangbad Pratidin', 'url': 'https://www.sangbadpratidin.in/feed/', 'kind': 'rss', 'language': 'bn'},
    {'name': 'Uttarbanga Sambad', 'url': 'https://www.uttarbangasambad.com/feed', 'kind': 'rss', 'language': 'bn'},
]


def seed_sources(conn) -> int:
    created = 0
    for s in DEFAULT_SOURCES:
        row = conn.execute('SELECT id FROM sources WHERE url = %s', (s['url'],)).fetchone()
        if row:
            continue
        conn.execute(
            "INSERT INTO sources (name, url, kind, language) VALUES (%s, %s, %s, %s)",
            (s['name'], s['url'], s['kind'], s['language']),
        )
        created += 1
    return created
