"""Seed one clearly-marked story so the dashboard has something to render.

    uv run python scripts/seed_demo.py          # insert
    uv run python scripts/seed_demo.py --clean  # remove
"""

from __future__ import annotations

import sys
import uuid

from newsroom.config import get_settings
from newsroom.db import connection
from newsroom.normalize import canonical_url, digest, fingerprint, normalize_title

URL = "https://example.com/demo-newsroom-dashboard-check"
TITLE = "Demo story — dashboard check (not real news)"
HEADLINE = "পরীক্ষামূলক খবর: এই পোস্টটি ড্যাশবোর্ড যাচাইয়ের জন্য তৈরি, আসল সংবাদ নয়"
BODY = [
    "এটি একটি পরীক্ষামূলক খবর। এই লেখাটি ড্যাশবোর্ড ও অনুমোদন ব্যবস্থা যাচাই করার জন্য "
    "কৃত্রিমভাবে তৈরি করা হয়েছে।",
    "এখানে কোনো বাস্তব ঘটনা, ব্যক্তি বা প্রতিষ্ঠানের কথা বলা হয়নি।",
]


def main() -> int:
    settings = get_settings()
    with connection(settings) as conn:
        if "--clean" in sys.argv:
            conn.execute("DELETE FROM stories WHERE canonical_url = %s", (URL,))
            conn.execute("DELETE FROM sources WHERE url = %s", (URL + "/feed",))
            print("demo data removed")
            return 0

        conn.execute(
            """
            INSERT INTO sources (name, url, kind, language, reliability)
            VALUES ('Demo Source', %s, 'rss', 'bn', 'low')
            ON CONFLICT (url) DO NOTHING
            """,
            (URL + "/feed",),
        )
        source_id = conn.execute("SELECT id FROM sources WHERE url = %s", (URL + "/feed",)).fetchone()["id"]

        canon = canonical_url(URL)
        story_id = conn.execute(
            """
            INSERT INTO stories
                (canonical_url, url_hash, title, title_hash, fingerprint, source_id,
                 status, category, priority)
            VALUES (%s, %s, %s, %s, %s, %s, 'awaiting_approval', 'demo', 50)
            ON CONFLICT (url_hash) DO UPDATE SET status = 'awaiting_approval'
            RETURNING id
            """,
            (
                canon,
                digest(canon),
                TITLE,
                digest(normalize_title(TITLE)),
                fingerprint(canonical=canon, title=TITLE),
                source_id,
            ),
        ).fetchone()["id"]

        conn.execute(
            """
            INSERT INTO content_drafts
                (story_id, version, kind, headline, dek, body_paragraphs, sources, char_count, status)
            VALUES (%s, 1, 'straight', %s, %s, %s::jsonb, %s::jsonb, %s, 'approved')
            ON CONFLICT (story_id, version) DO NOTHING
            """,
            (
                story_id,
                HEADLINE,
                "ডেমো ড্রাফট",
                f'["{BODY[0]}", "{BODY[1]}"]',
                f'[{{"url": "{URL}", "title": "Demo"}}]',
                sum(len(p) for p in BODY),
            ),
        )
        # A verified claim and a research source, so the report panel has content.
        conn.execute(
            """
            INSERT INTO research_sources (story_id, url, canonical_url, title, publisher, kind)
            VALUES (%s, %s, %s, 'Demo', 'Demo Source', 'news')
            ON CONFLICT (story_id, canonical_url) DO NOTHING
            """,
            (story_id, URL, canon),
        )
        print(f"seeded story {story_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
