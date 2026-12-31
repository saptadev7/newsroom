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
def connection(settings: Settings | None = None) -> Iterator[psycopg.Connection]:
    """A transaction-scoped connection. Commits on clean exit, rolls back on error."""
    settings = settings or get_settings()
    conn = psycopg.connect(settings.require_database(), row_factory=dict_row, connect_timeout=20)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def migrate(settings: Settings | None = None) -> list[str]:
    """Apply every unapplied .sql file in db/migrations, in filename order."""
    settings = settings or get_settings()
    applied: list[str] = []
    with connection(settings) as conn:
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


def claim_jobs(conn: psycopg.Connection, worker: str, limit: int) -> list[dict]:
    """Atomically lease up to `limit` due jobs. Safe with many workers at once."""
    rows = conn.execute(
        """
        UPDATE jobs SET
            status = 'running',
            locked_by = %s,
            locked_at = now(),
            attempts = attempts + 1,
            updated_at = now()
        WHERE id IN (
            SELECT id FROM jobs
            WHERE status = 'pending' AND run_after <= now()
            ORDER BY priority, run_after
            LIMIT %s
            FOR UPDATE SKIP LOCKED
        )
        RETURNING id, kind, payload, attempts, max_attempts
        """,
        (worker, limit),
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


def finish_job(conn: psycopg.Connection, job_id) -> None:
    conn.execute(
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
