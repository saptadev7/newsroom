from __future__ import annotations

import feedparser


def parse_feed(text: str) -> list:
    """Return [{'url': ..., 'title': ...}] for each RSS/Atom/Google-News item."""
    data = feedparser.parse(text.encode('utf-8'))
    items = []
    for entry in data.entries:
        url = getattr(entry, 'link', None) or ''
        if not url:
            continue
        title = entry.get('title') or ''
        items.append({'url': url, 'title': title})
    return items
