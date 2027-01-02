"""Discovery against the real database: identity and de-duplication."""

from __future__ import annotations

import os
import uuid

import psycopg
import pytest

from newsroom.config import get_settings
from newsroom.db import migrate
from newsroom.discovery import store_item

pytestmark = pytest.mark.skipif(
    not os.environ.get("DATABASE_URL") and not get_settings().database_url,
    reason="no DATABASE_URL configured",
)


@pytest.fixture(scope="module", autouse=True)
def _schema():
    migrate()


@pytest.fixture
def conn():
    with psycopg.connect(
        get_settings().require_database(),
        row_factory=psycopg.rows.dict_row,
        autocommit=True,
    ) as c:
        yield c


def _source(conn, marker: str) -> dict:
    url = f"https://test.example/{marker}/feed"
    row = conn.execute(
        "INSERT INTO sources (name, url, kind) VALUES (%s, %s, 'rss') "
        "ON CONFLICT (url) DO UPDATE SET name = EXCLUDED.name RETURNING id",
        (f"test-{marker}", url),
    ).fetchone()
    return {"id": row["id"], "name": f"test-{marker}"}


def test_same_url_is_stored_once(conn):
    source = _source(conn, uuid.uuid4().hex)
    item = {"url": f"https://a.example/{uuid.uuid4().hex}", "title": "Story one Ram Mandir"}
    try:
        assert store_item(conn, source, item) == "new"
        assert store_item(conn, source, item) == "duplicate"
        n = conn.execute(
            "SELECT count(*) AS n FROM stories WHERE canonical_url = %s",
            (item["url"],),
        ).fetchone()["n"]
        assert n == 1
    finally:
        conn.execute("DELETE FROM stories WHERE canonical_url = %s", (item["url"],))
        conn.execute("DELETE FROM sources WHERE name = %s", (source["name"],))


def test_tracking_parameters_do_not_create_a_second_story(conn):
    source = _source(conn, uuid.uuid4().hex)
    base = f"https://b.example/{uuid.uuid4().hex}"
    first = {"url": base, "title": "Same headline Ram Mandir"}
    second = {"url": base + "?utm_source=twitter", "title": "Same headline Ram Mandir"}
    try:
        assert store_item(conn, source, first) == "new"
        assert store_item(conn, source, second) == "duplicate"
    finally:
        conn.execute("DELETE FROM stories WHERE canonical_url = %s", (base,))
        conn.execute("DELETE FROM sources WHERE name = %s", (source["name"],))


def test_same_headline_different_url_is_a_duplicate(conn):
    source = _source(conn, uuid.uuid4().hex)
    token = uuid.uuid4().hex
    title = "Identical headline Ram Mandir " + token
    a = {"url": f"https://c.example/{token}/a", "title": title}
    b = {"url": f"https://c.example/{token}/b", "title": title}
    try:
        assert store_item(conn, source, a) == "new"
        assert store_item(conn, source, b) == "duplicate"
    finally:
        conn.execute("DELETE FROM stories WHERE title_hash = (SELECT title_hash FROM stories WHERE canonical_url = %s)", (a["url"],))
        conn.execute("DELETE FROM sources WHERE name = %s", (source["name"],))


def test_failed_source_records_the_error(conn):
    """A dead feed must not take the tick down with it."""
    name = f"test-dead-{uuid.uuid4().hex}"
    row = conn.execute(
        "INSERT INTO sources (name, url, kind, next_check_at) "
        "VALUES (%s, 'http://127.0.0.1:9/nope', 'rss', now()) RETURNING id",
        (name,),
    ).fetchone()
    # Only this source may be due, or the test would ingest everybody's feeds.
    conn.execute("UPDATE sources SET active = false WHERE id <> %s", (row["id"],))
    try:
        from newsroom.discovery import run_discovery

        stats = run_discovery(conn, get_settings())
        assert stats["errors"] >= 1
        rec = conn.execute(
            "SELECT last_error FROM sources WHERE id = %s", (row["id"],)
        ).fetchone()
        assert rec["last_error"]
    finally:
        conn.execute("DELETE FROM sources WHERE name = %s", (name,))
        conn.execute("UPDATE sources SET active = true WHERE url NOT LIKE 'http://127.0.0.1%%'")
