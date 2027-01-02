"""Postgres access: connections, migrations, job leasing.

There is no Redis and no broker. The jobs table is the queue, and
`FOR UPDATE SKIP LOCKED` makes concurrent workers safe without coordination.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from .config import Settings, get_settings

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "db" / "migrations"


@contextmanager
def connection(
    settings: Settings | None = None, *, autocommit: bool = True
) -> Iterator[psycopg.Connection]:
    """A connection that commits each statement unless told otherwise.

    Autocommit is the default on purpose. A pipeline stage runs an HTTP fetch
    and a model call that can take minutes, and holding a transaction open
    across that wait is exactly what a serverless Postgres (Neon) kills with
    `idle_in_transaction_session_timeout`. Progress is recorded as row statuses,
    so every write here is safe to apply on its own; nothing needs a long
    transaction. Pass `autocommit=False` for work that must be all-or-nothing.
    """
    settings = settings or get_settings()
    conn = psycopg.connect(
        settings.require_database(),
        row_factory=dict_row,
        connect_timeout=20,
        autocommit=autocommit,
    )
    try:
        yield conn
        if not conn.autocommit:
            conn.commit()
    except Exception:
        if not conn.autocommit and not conn.closed and not conn.broken:
            try:
                conn.rollback()
            except psycopg.Error:
                pass
        raise
    finally:
        try:
            conn.close()
        except psycopg.Error:
            pass


def migrate(settings: Settings | None = None) -> list[str]:
    """Apply every unapplied .sql file in db/migrations, in filename order."""
    settings = settings or get_settings()
    applied: list[str] = []
    # A migration is the one thing here that must be all-or-nothing.
    with connection(settings, autocommit=False) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version    text PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )
        done = {row["version"] for row in conn.execute("SELECT version FROM schema_migrations")}
        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            if path.name in done:
                continue
            conn.execute(path.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (path.name,))
            applied.append(path.name)
    return applied


def heartbeat(conn: psycopg.Connection, worker: str, note: str = "") -> None:
    """Record that this worker is alive. The dashboard and Actions both read this."""
    conn.execute(
        """
        INSERT INTO heartbeat (worker, last_seen, note) VALUES (%s, now(), %s)
        ON CONFLICT (worker) DO UPDATE
            SET last_seen = now(), note = EXCLUDED.note
        """,
        (worker, note),
    )


def claim_jobs(
    conn: psycopg.Connection, worker: str, limit: int, kinds: list[str] | None = None
) -> list[dict]:
    """Atomically lease up to `limit` due jobs. Safe with many workers at once.

    `kinds` narrows the claim to specific job kinds; the integration tests use it
    so a test run can never lease real pipeline work out from under a tick.
    """
    kind_filter = "AND kind = ANY(%s)" if kinds else ""
    params: tuple = (worker, kinds, limit) if kinds else (worker, limit)
    rows = conn.execute(
        f"""
        UPDATE jobs SET
            status = 'running',
            locked_by = %s,
            locked_at = now(),
            attempts = attempts + 1,
            updated_at = now()
        WHERE id IN (
            SELECT id FROM jobs
            WHERE status = 'pending' AND run_after <= now() {kind_filter}
            ORDER BY priority, run_after
            LIMIT %s
            FOR UPDATE SKIP LOCKED
        )
        RETURNING id, kind, payload, attempts, max_attempts
        """,
        params,
    )
    return list(rows)


def requeue_stale(conn: psycopg.Connection, lease_seconds: int) -> int:
    """Return jobs whose worker died mid-run (process killed, runner cancelled)."""
    rows = conn.execute(
        """
        UPDATE jobs SET
            status = 'pending',
            locked_by = NULL,
            locked_at = NULL,
            run_after = now(),
            updated_at = now(),
            last_error = coalesce(last_error, 'lease expired')
        WHERE status = 'running'
          AND locked_at < now() - make_interval(secs => %s)
        RETURNING id
        """,
        (lease_seconds,),
    )
    return len(list(rows))


def reset_orphan_story_status(conn: psycopg.Connection) -> list[dict]:
    """Step a story back when the job that moved it forward died.

    A story parked at 'researching' or 'writing_pending' with no live job is
    invisible forever: nothing re-queues it and no stage will touch it. This
    returns those rows so the caller can re-enqueue the right job.
    """
    rows = conn.execute(
        """
        UPDATE stories s SET status = CASE
                 WHEN s.status = 'researching'     THEN 'discovered'
                 WHEN s.status = 'writing_pending' THEN 'verified'
                 ELSE s.status END
        WHERE s.status IN ('researching', 'writing_pending')
          AND NOT EXISTS (
              SELECT 1 FROM jobs j
              WHERE j.status IN ('pending', 'running')
                AND j.payload->>'story_id' = s.id::text
          )
        RETURNING id, status
        """
    )
    return list(rows)


def finish_job(conn: psycopg.Connection, job_id) -> None:    conn.execute(
        "UPDATE jobs SET status = 'done', locked_by = NULL, updated_at = now() WHERE id = %s",
        (job_id,),
    )


def fail_job(conn: psycopg.Connection, job: dict, error: str, settings: Settings) -> str:
    """Retry with exponential backoff, or park the job. Never silently drop it."""
    attempts = job["attempts"]
    max_attempts = job["max_attempts"]
    if attempts >= max_attempts:
        conn.execute(
            """
            UPDATE jobs SET status = 'dead', locked_by = NULL, last_error = %s, updated_at = now()
            WHERE id = %s
            """,
            (error[:4000], job["id"]),
        )
        return "dead"
    delay = min(settings.backoff_base_seconds * (2 ** (attempts - 1)), settings.backoff_max_seconds)
    conn.execute(
        """
        UPDATE jobs SET
            status = 'pending',
            locked_by = NULL,
            locked_at = NULL,
            last_error = %s,
            run_after = now() + make_interval(secs => %s),
            updated_at = now()
        WHERE id = %s
        """,
        (error[:4000], delay, job["id"]),
    )
    return "retry"


def enqueue(conn: psycopg.Connection, kind: str, payload: dict | None = None,
            *, dedupe_key: str | None = None, priority: int = 100,
            run_after_sql: str = "now()", run_after_params: tuple = ()) -> bool:
    """Insert a job. Returns False when dedupe_key already exists (idempotency)."""
    row = conn.execute(
        f"""
        INSERT INTO jobs (kind, payload, dedupe_key, priority, run_after)
        VALUES (%s, %s::jsonb, %s, %s, {run_after_sql})
        ON CONFLICT (dedupe_key) DO NOTHING
        RETURNING id
        """,
        (kind, psycopg.types.json.Jsonb(payload or {}), dedupe_key, priority, *run_after_params),
    ).fetchone()
    return row is not None


def prune_retention(conn) -> dict:
    """Delete old operational rows so tables don't grow forever.

    Core data (stories, drafts, reports, publications) is kept indefinitely.
    Jobs older than 7 days, agent_runs older than 90 days, and Agent Reach
    usage older than 30 days are removed. Returns counts of deleted rows.
    """
    deleted = {}
    deleted["jobs"] = conn.execute(
        """DELETE FROM jobs
           WHERE status IN ('done', 'dead')
             AND updated_at < now() - interval '7 days'"""
    ).rowcount
    deleted["agent_runs"] = conn.execute(
        """DELETE FROM agent_runs
           WHERE finished_at < now() - interval '90 days'"""
    ).rowcount
    deleted["agent_reach_usage"] = conn.execute(
        """DELETE FROM agent_reach_usage
           WHERE created_at < now() - interval '30 days'"""
    ).rowcount
    return deleted
