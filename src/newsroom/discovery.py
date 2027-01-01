"""Discovery: turn due sources into candidate stories."""

from __future__ import annotations

from .db import enqueue
from .discovery_feed import parse_feed
from .fetchers import make_fetcher
from .normalize import canonical_url, digest, fingerprint, normalize_title
from .stance import passes_filter, score_story


def due_sources(conn, force: bool = False):
    """Sources whose schedule has come round, or all active ones when forced."""
    if force:
        return conn.execute(
            "SELECT id, name, url, kind, interval_minutes FROM sources "
            "WHERE active ORDER BY id"
        ).fetchall()
    return conn.execute(
        "SELECT id, name, url, kind, interval_minutes FROM sources "
        "WHERE active AND next_check_at <= now() ORDER BY id"
    ).fetchall()


def run_discovery(conn, settings, force: bool = False) -> dict:
    """Fetch every due source. Failures record themselves and never stop others."""
    fetcher = make_fetcher(settings.fetcher)
    stats = {"sources": 0, "items": 0, "new": 0, "duplicates": 0, "errors": 0}
    for source in due_sources(conn, force):
        stats["sources"] += 1
        try:
            body = fetcher.get(source["url"])
            items = parse_feed(body)[: settings.max_items_per_source]
        except Exception as exc:
            conn.execute(
                "UPDATE sources SET last_error = %s, last_error_at = now(), "
                "next_check_at = now() + make_interval(mins => interval_minutes) WHERE id = %s",
                (f"{type(exc).__name__}: {exc}"[:500], source["id"]),
            )
            stats["errors"] += 1
            continue
        for item in items:
            stats["items"] += 1
            if store_item(conn, source, item):
                stats["new"] += 1
            else:
                stats["duplicates"] += 1
        conn.execute(
            "UPDATE sources SET last_ok_at = now(), last_error = NULL, "
            "next_check_at = now() + make_interval(mins => interval_minutes) WHERE id = %s",
            (source["id"],),
        )
    return stats


def store_item(conn, source, item) -> bool:
    """Insert a story unless its identity is already known. True if new."""
    canon = canonical_url(item.get("url") or "")
    title = (item.get("title") or "").strip()
    summary = (item.get("summary") or item.get("description") or "").strip()
    if not canon or not title:
        return False

    score, matches = score_story(title, summary)
    if not passes_filter(score):
        # Below the Hindu-watcher relevance threshold — archive silently so the
        # expensive research stage never sees it.
        cols = (
            "canonical_url, url_hash, title, title_hash, fingerprint, "
            "source_id, status, relevance_score, stance_matches"
        )
        placeholders = "%s, %s, %s, %s, %s, %s, 'archived', %s, %s"
        conn.execute(
            f"INSERT INTO stories ({cols}) VALUES ({placeholders})",
            (
                canon,
                digest(canon),
                title,
                digest(normalize_title(title)),
                fingerprint(canonical=canon, title=title),
                source["id"],
                score,
                ",".join(matches),
            ),
        )
        return False

    url_hash = digest(canon)
    if conn.execute("SELECT 1 FROM stories WHERE url_hash = %s", (url_hash,)).fetchone():
        return False

    fp = fingerprint(canonical=canon, title=title)
    if conn.execute("SELECT 1 FROM stories WHERE fingerprint = %s", (fp,)).fetchone():
        return False

    # Same normalised headline under a different URL is syndication or a
    # re-publish. Treating it as a duplicate is the safer editorial choice:
    # one story, one post. If it turns out to be genuinely new, the row is in
    # the database and can be promoted by hand rather than silently doubled.
    title_hash = digest(normalize_title(title))
    if conn.execute("SELECT 1 FROM stories WHERE title_hash = %s", (title_hash,)).fetchone():
        return False

    cols = (
        "canonical_url, url_hash, title, title_hash, fingerprint, "
        "source_id, status, relevance_score, stance_matches"
    )
    placeholders = "%s, %s, %s, %s, %s, %s, 'discovered', %s, %s"
    story = conn.execute(
        f"INSERT INTO stories ({cols}) VALUES ({placeholders}) RETURNING id",
        (
            canon,
            url_hash,
            title,
            title_hash,
            fp,
            source["id"],
            score,
            ",".join(matches),
        ),
    ).fetchone()
    # Discovery only queues research; the tick does the work.
    enqueue(
        conn,
        "research",
        {"story_id": str(story["id"])},
        dedupe_key=f"research:{story['id']}",
    )
    return True
