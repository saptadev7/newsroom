"""Discovery: turn due sources into candidate stories."""

from __future__ import annotations

from urllib.parse import urlsplit

from .db import enqueue
from .discovery_feed import parse_feed
from .fetchers import make_fetcher
from .normalize import (
    canonical_url,
    digest,
    fingerprint,
    lexical_similarity,
    normalize_title,
)
from .stance import passes_filter, score_story

# A headline this close to a story already in play is the same event reported
# again. Research once and keep the sibling URL as corroboration instead of
# paying for a second research + draft + card.
CLUSTER_THRESHOLD = 0.65
CLUSTER_LOOKBACK_DAYS = 3
CLUSTER_CANDIDATE_LIMIT = 300


def cluster_candidates(conn):
    """Recent live stories that a new headline can be clustered onto."""
    return conn.execute(
        """SELECT id, title FROM stories
           WHERE merged_into IS NULL
             AND status NOT IN ('archived', 'rejected')
             AND discovered_at >= now() - make_interval(days => %s)
           ORDER BY discovered_at DESC
           LIMIT %s""",
        (CLUSTER_LOOKBACK_DAYS, CLUSTER_CANDIDATE_LIMIT),
    ).fetchall()


def find_cluster_leader(candidates, title):
    """Return the closest recent story when the headline is the same event."""
    best = None
    for row in candidates:
        if not row["title"]:
            continue
        similarity = lexical_similarity(title, row["title"])
        if similarity >= CLUSTER_THRESHOLD and (best is None or similarity > best[0]):
            best = (similarity, row)
    return best[1] if best else None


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
    stats = {"sources": 0, "items": 0, "new": 0, "duplicates": 0, "clustered": 0, "errors": 0}
    candidates = cluster_candidates(conn)
    for source in due_sources(conn, force):
        stats["sources"] += 1
        try:
            body = fetcher.get(source["url"])
            items = parse_feed(body)[: settings.max_items_per_source]
            # Source responded: clear its failure count.
            conn.execute(
                "UPDATE sources SET consecutive_failures = 0 WHERE id = %s",
                (source["id"],),
            )
        except Exception as exc:
            conn.execute(
                """UPDATE sources
                   SET consecutive_failures = consecutive_failures + 1,
                       last_error = %s, last_error_at = now(),
                       next_check_at = now() + make_interval(mins => interval_minutes)
                   WHERE id = %s""",
                (f"{type(exc).__name__}: {exc}"[:500], source["id"]),
            )
            row = conn.execute(
                "SELECT consecutive_failures FROM sources WHERE id = %s",
                (source["id"],),
            ).fetchone()
            if row and row["consecutive_failures"] >= 3:
                conn.execute(
                    "UPDATE sources SET active = false WHERE id = %s",
                    (source["id"],),
                )
            stats["errors"] += 1
            continue
        for item in items:
            stats["items"] += 1
            outcome = store_item(conn, source, item, candidates)
            if outcome == "new":
                stats["new"] += 1
            elif outcome == "clustered":
                stats["clustered"] += 1
            else:
                stats["duplicates"] += 1
        conn.execute(
            "UPDATE sources SET last_ok_at = now(), last_error = NULL, "
            "next_check_at = now() + make_interval(mins => interval_minutes) WHERE id = %s",
            (source["id"],),
        )
    return stats


def store_item(conn, source, item, candidates=None) -> str:
    """Insert a story unless its identity or event is already known.

    Returns 'new', 'clustered' or 'duplicate'.
    """
    canon = canonical_url(item.get("url") or "")
    title = (item.get("title") or "").strip()
    summary = (item.get("summary") or item.get("description") or "").strip()
    if not canon or not title:
        return "duplicate"

    score, matches = score_story(title, summary)

    url_hash = digest(canon)
    if conn.execute("SELECT 1 FROM stories WHERE url_hash = %s", (url_hash,)).fetchone():
        return "duplicate"

    fp = fingerprint(canonical=canon, title=title)
    if conn.execute("SELECT 1 FROM stories WHERE fingerprint = %s", (fp,)).fetchone():
        return "duplicate"

    # Same normalised headline under a different URL is syndication or a
    # re-publish. Treating it as a duplicate is the safer editorial choice:
    # one story, one post. If it turns out to be genuinely new, the row is in
    # the database and can be promoted by hand rather than silently doubled.
    title_hash = digest(normalize_title(title))
    if conn.execute("SELECT 1 FROM stories WHERE title_hash = %s", (title_hash,)).fetchone():
        return "duplicate"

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
                url_hash,
                title,
                title_hash,
                fp,
                source["id"],
                score,
                ",".join(matches),
            ),
        )
        return "duplicate"

    # Same event, different outlet: attach the article as corroboration to the
    # story already in play instead of creating a second research job and card.
    leader = find_cluster_leader(candidates or [], title)
    if leader:
        conn.execute(
            """INSERT INTO research_sources (story_id, url, canonical_url, title, publisher, kind)
               VALUES (%s, %s, %s, %s, %s, 'news')
               ON CONFLICT (story_id, canonical_url) DO NOTHING""",
            (
                leader["id"],
                canon,
                canon,
                title,
                urlsplit(canon).hostname,
            ),
        )
        return "clustered"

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
    if candidates is not None:
        candidates.append({"id": story["id"], "title": title})
    # Discovery only queues research; the tick does the work.
    enqueue(
        conn,
        "research",
        {"story_id": str(story["id"])},
        dedupe_key=f"research:{story['id']}",
    )
    return "new"
