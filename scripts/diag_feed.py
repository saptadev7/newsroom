import sys

from newsroom.config import get_settings
from newsroom.discovery_feed import parse_feed
from newsroom.fetchers import make_fetcher
from newsroom.normalize import canonical_url

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

s = get_settings()
f = make_fetcher(s.fetcher)

for url in ('https://feeds.bbci.co.uk/news/rss.xml', 'https://news.google.com/rss/search?q=india'):
    body = f.get(url)
    items = parse_feed(body)
    empty_title = sum(1 for i in items if not i['title'].strip())
    print(f'{url[:45]:45} items={len(items):4} empty_title={empty_title}')
    for it in items[:4]:
        print('   ', repr(it['title'][:70]), '|', it['url'][:80])
        print('    canon:', canonical_url(it['url'])[:90])
