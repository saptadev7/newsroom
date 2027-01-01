from newsroom.config import get_settings
from newsroom.db import connection

s = get_settings()
keep_urls = [
    "https://organiser.org/feed/",
    "https://www.opindia.com/feed/",
    "https://hindupost.in/feed/",
    "https://pgurus.com/feed",
    "https://www.republicworld.com/rss/india.xml",
    "https://www.news18.com/rss/india.xml",
    "https://www.amarujala.com/rss/india-news.xml",
    "https://timesofindia.indiatimes.com/rssfeedstopstories.cms",
    "https://www.hindustantimes.com/feeds/rss/india-news/rssfeed.xml",
    "https://www.sangbadpratidin.in/feed/",
    "https://www.uttarbangasambad.com/feed",
]
with connection(s) as c:
    deactivated = c.execute(
        """UPDATE sources SET active = false WHERE active = true AND url <> ALL(%s)""",
        (keep_urls,),
    ).rowcount
    print("deactivated:", deactivated)
    print("\n=== active sources ===")
    for r in c.execute("SELECT name FROM sources WHERE active = true ORDER BY name").fetchall():
        print("  ", r["name"])
