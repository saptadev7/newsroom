"""Integration tests for the queue. They need a real Postgres.

Skipped automatically when DATABASE_URL is absent, so `pytest` still passes on
a machine with no database. Every test builds its own rows with a unique
dedupe key and removes them afterwards: no test touches another's data.
"""

from __future__ import annotations

import os
import uuid

import psycopg
import pytest

from newsroom.config import Settings, get_settings
from newsroom.db import (
    claim_jobs,
    enqueue,
    fail_job,
    heartbeat,
    migrate,
    requeue_stale,
)

pytestmark = pytest.mark.skipif(
    not os.environ.get("DATABASE_URL") and not get_settings().database_url,
    reason="no DATABASE_URL configured",
)


@pytest.fixture(scope="module", autouse=True)
def _schema():
    migrate()


@pytest.fixture(autouse=True)
def _cleanup_test_jobs(conn):
    """Remove leftover test jobs from previous failed runs so each test is isolated."""
    conn.execute("DELETE FROM jobs WHERE dedupe_key LIKE 'test-%'")
    conn.execute("DELETE FROM heartbeat WHERE worker LIKE 'worker-%'")
    yield


@pytest.fixture
def settings() -> Settings:
    return get_settings()


@pytest.fixture
def conn(settings):
    with psycopg.connect(
        settings.require_database(),
        row_factory=psycopg.rows.dict_row,
        autocommit=True,
    ) as c:
        yield c


def _key() -> str:
    return f"test-{uuid.uuid4()}"


# claim_jobs scans the whole queue, and a real deployment always has live jobs
# in it. Pin the test job to the front of the ordering so the assertion is about
# this job, never about whatever production happened to leave lying around.
FIRST = -1_000_000


def _pin_first(conn, key: str) -> None:
    conn.execute(
        """UPDATE jobs SET priority = %s, run_after = now() - interval '1 minute'
           WHERE dedupe_key = %s""",
        (FIRST, key),
    )


def test_enqueue_is_idempotent_on_dedupe_key(conn):
    key = _key()
    try:
        assert enqueue(conn, "noop", dedupe_key=key) is True
        assert enqueue(conn, "noop", dedupe_key=key) is False
        rows = conn.execute("SELECT count(*) AS n FROM jobs WHERE dedupe_key = %s", (key,)).fetchone()
        assert rows["n"] == 1
    finally:
        conn.execute("DELETE FROM jobs WHERE dedupe_key = %s", (key,))


def test_claim_is_exclusive_across_workers(conn, settings):
    key = _key()
    conn.execute("DELETE FROM jobs WHERE dedupe_key = %s", (key,))
    try:
        enqueue(conn, "noop", dedupe_key=key)
        _pin_first(conn, key)
        first = claim_jobs(conn, "worker-a", 10)
        second = claim_jobs(conn, "worker-b", 10)
        mine = [j for j in first if j["kind"] == "noop"]
        assert mine, "the queued job must be claimed"
        overlap = {j["id"] for j in first} & {j["id"] for j in second}
        assert not overlap, "a job must never be claimed by two workers"
    finally:
        conn.execute("DELETE FROM jobs WHERE dedupe_key = %s", (key,))


def test_retry_then_dead_letter(conn, settings):
    key = _key()
    conn.execute("DELETE FROM jobs WHERE dedupe_key = %s", (key,))
    try:
        enqueue(conn, "noop", dedupe_key=key)
        row = conn.execute("SELECT id FROM jobs WHERE dedupe_key = %s", (key,)).fetchone()
        conn.execute("UPDATE jobs SET max_attempts = 2, run_after = now() WHERE id = %s", (row["id"],))
        _pin_first(conn, key)

        claimed = [j for j in claim_jobs(conn, "worker-retry", 50) if j["id"] == row["id"]]
        assert len(claimed) == 1
        state = fail_job(conn, claimed[0], "boom", settings)
        assert state == "retry"

        after = conn.execute(
            "SELECT status, attempts, run_after > now() AS delayed FROM jobs WHERE id = %s",
            (row["id"],),
        ).fetchone()
        assert after["status"] == "pending"
        assert after["delayed"] is True, "a retry must wait, not spin"
        assert after["attempts"] == 1

        # Make it due immediately so the second attempt can be claimed.
        conn.execute("UPDATE jobs SET run_after = now() WHERE id = %s", (row["id"],))
        claimed = [j for j in claim_jobs(conn, "worker-retry", 50) if j["id"] == row["id"]]
        assert len(claimed) == 1
        assert fail_job(conn, claimed[0], "boom again", settings) == "dead"

        final = conn.execute("SELECT status FROM jobs WHERE id = %s", (row["id"],)).fetchone()
        assert final["status"] == "dead", "exhausted jobs must park, never vanish"
    finally:
        conn.execute("DELETE FROM jobs WHERE dedupe_key = %s", (key,))


def test_stale_lease_is_recovered(conn, settings):
    """A runner that dies mid-job must not strand the work."""
    key = _key()
    conn.execute("DELETE FROM jobs WHERE dedupe_key = %s", (key,))
    try:
        enqueue(conn, "noop", dedupe_key=key)
        row = conn.execute("SELECT id FROM jobs WHERE dedupe_key = %s", (key,)).fetchone()
        _pin_first(conn, key)
        claimed = [j for j in claim_jobs(conn, "worker-dies", 50) if j["id"] == row["id"]]
        assert claimed
        conn.execute(
            "UPDATE jobs SET locked_at = now() - interval '2 hours' WHERE id = %s", (row["id"],)
        )
        assert requeue_stale(conn, 1800) >= 1
        recovered = conn.execute(
            "SELECT status, locked_by FROM jobs WHERE id = %s", (row["id"],)
        ).fetchone()
        assert recovered["status"] == "pending"
        assert recovered["locked_by"] is None
    finally:
        conn.execute("DELETE FROM jobs WHERE dedupe_key = %s", (key,))


def test_heartbeat_upserts_one_row_per_worker(conn):
    worker = f"hb-{uuid.uuid4()}"
    try:
        heartbeat(conn, worker, "first")
        heartbeat(conn, worker, "second")
        rows = conn.execute(
            "SELECT count(*) AS n, max(note) AS note FROM heartbeat WHERE worker = %s", (worker,)
        ).fetchone()
        assert rows["n"] == 1
        assert rows["note"] == "second"
    finally:
        conn.execute("DELETE FROM heartbeat WHERE worker = %s", (worker,))


def test_requeue_stale_recovers_dead_worker(conn, settings):
    key = _key()
    try:
        enqueue(conn, "noop", dedupe_key=key)
        # Simulate a worker that claimed the job then died.
        conn.execute(
            """UPDATE jobs SET status='running', locked_by='worker-dead',
               locked_at = now() - interval '10 minutes', attempts=1, priority = %s
               WHERE dedupe_key=%s""",
            (FIRST, key),
        )
        row = conn.execute("SELECT id,status FROM jobs WHERE dedupe_key=%s", (key,)).fetchone()
        assert row["status"] == "running"
        n = requeue_stale(conn, settings.job_lease_seconds)
        assert n >= 1
        row2 = conn.execute("SELECT status,locked_by FROM jobs WHERE id=%s", (row["id"],)).fetchone()
        assert row2["status"] == "pending"
        assert row2["locked_by"] is None
        # can be claimed again
        claimed2 = [j for j in claim_jobs(conn, "worker-b", 50) if str(j["id"]) == str(row["id"])]
        assert len(claimed2) == 1
    finally:
        conn.execute("DELETE FROM jobs WHERE dedupe_key = %s", (key,))
