"""Command line entry point: `newsroom <command>`.

Used identically by a developer on Windows and by the GitHub Actions tick.
"""

from __future__ import annotations

import argparse
import atexit
import datetime
import json
import sys
import traceback
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import __version__
from .config import get_settings
from .db import (
    claim_jobs,
    connection,
    enqueue,
    fail_job,
    finish_job,
    heartbeat,
    migrate,
    prune_retention,
    requeue_stale,
    reset_orphan_story_status,
)
from .handlers import HANDLERS

# Only one tick may run at a time across the Windows task, GitHub Actions and
# the Cloudflare cron. The lock lives on a session held for the process's life,
# so it releases automatically when the tick exits or is killed.
TICK_LOCK_KEY = 918273645
_TICK_LOCK_CONN = None

# Stages that spend a model call. Render and publish are free, so a drain may
# keep running them after the LLM budget is spent.
LLM_KINDS = frozenset({"research", "write", "review", "verify"})


def _acquire_tick_lock(settings) -> bool:
    """Take the global tick lock, or return False if another tick holds it."""
    global _TICK_LOCK_CONN
    _TICK_LOCK_CONN = psycopg.connect(
        settings.require_database(),
        row_factory=dict_row,
        connect_timeout=20,
        autocommit=True,
    )
    row = _TICK_LOCK_CONN.execute(
        "SELECT pg_try_advisory_lock(%s) AS ok", (TICK_LOCK_KEY,)
    ).fetchone()
    ok = bool(row and row["ok"])
    if ok:
        # Always release the lock when the process exits, even if killed.
        atexit.register(
            _TICK_LOCK_CONN.execute,
            "SELECT pg_advisory_unlock(%s)",
            (TICK_LOCK_KEY,),
        )
    return ok



def _cmd_migrate(_args) -> int:
    applied = migrate()
    from .default_sources import seed_sources

    with connection() as conn:
        created = seed_sources(conn)
    print(json.dumps({"applied": applied, "seeded_sources": created}))
    return 0


def _cmd_discover(args) -> int:
    from .discovery import run_discovery

    settings = get_settings()
    with connection(settings) as conn:
        print(json.dumps(run_discovery(conn, settings, force=args.force)))
    return 0


def _cmd_research(args) -> int:
    from .research import run_research

    settings = get_settings()
    with connection(settings) as conn:
        rows = conn.execute(
            "SELECT id FROM stories WHERE status = 'discovered' "
            "ORDER BY discovered_at DESC LIMIT %s",
            (args.limit,),
        ).fetchall()

    results = []
    for row in rows:
        try:
            with connection(settings) as conn:
                results.append(run_research(conn, settings, row["id"]))
        except Exception as exc:  # noqa: BLE001 - one story must not stop the batch
            # The failed transaction is already rolled back; the retry reset
            # needs its own connection or it raises InFailedSqlTransaction and
            # takes the rest of the batch with it.
            with connection(settings) as reset:
                reset.execute(
                    "UPDATE stories SET status = 'discovered' WHERE id = %s", (row["id"],)
                )
            results.append(
                {"story_id": str(row["id"]), "error": f"{type(exc).__name__}: {exc}"[:200]}
            )
        print(json.dumps(results[-1], ensure_ascii=False))
    print(json.dumps({"attempted": len(results)}))
    return 0


def _cmd_write(args) -> int:
    from .writing import run_write

    settings = get_settings()
    with connection(settings) as conn:
        rows = conn.execute(
            """SELECT s.id FROM stories s
               JOIN research_reports r ON r.story_id=s.id
               WHERE s.status='verified'
               AND NOT EXISTS (SELECT 1 FROM content_drafts d WHERE d.story_id=s.id)
               ORDER BY s.discovered_at DESC LIMIT %s""",
            (args.limit,),
        ).fetchall()
    results = []
    for row in rows:
        try:
            with connection(settings) as conn:
                results.append(run_write(conn, settings, row["id"]))
        except Exception as exc:  # noqa: BLE001
            results.append(
                {"story_id": str(row["id"]), "error": f"{type(exc).__name__}: {exc}"[:200]}
            )
        print(json.dumps(results[-1], ensure_ascii=False))
    print(json.dumps({"attempted": len(results)}))
    return 0


def _cmd_render(args) -> int:
    from .renderer import run_render

    settings = get_settings()
    with connection(settings) as conn:
        if args.draft_id:
            rows = [{"id": args.draft_id}]
        else:
            rows = conn.execute(
                """SELECT d.id FROM content_drafts d
                   LEFT JOIN generated_images g ON g.draft_id=d.id AND g.status='passed'
                   WHERE g.id IS NULL
                   ORDER BY d.created_at DESC LIMIT %s""",
                (args.limit,),
            ).fetchall()
    results = []
    for row in rows:
        with connection(settings) as conn:
            results.append(run_render(conn, settings, row["id"]))
        print(json.dumps(results[-1], ensure_ascii=False, default=str))
    return 0


def _cmd_publish(args) -> int:
    from .config import get_settings

    settings = get_settings()
    if settings.publish_provider == "telegram":
        from .publisher_telegram import run_publish
    else:
        from .publisher import run_publish

    with connection(settings) as conn:
        print(json.dumps(run_publish(conn, settings, args.story_id), default=str))
    return 0


def _cmd_publish_telegram(args) -> int:
    from .config import get_settings
    from .publisher_telegram import run_publish

    settings = get_settings()
    with connection(settings) as conn:
        print(json.dumps(run_publish(conn, settings, args.story_id), default=str))
    return 0


def _cmd_seed_sources(_args) -> int:
    from .default_sources import seed_sources

    with connection() as conn:
        created = seed_sources(conn)
    print(json.dumps({"created": created}))
    return 0


def _cmd_heartbeat(_args) -> int:
    settings = get_settings()
    with connection(settings) as conn:
        heartbeat(conn, settings.worker_id, note=f"cli v{__version__}")
    print(json.dumps({"worker": settings.worker_id, "ok": True}))
    return 0


def _cmd_enqueue(args) -> int:
    settings = get_settings()
    with connection(settings) as conn:
        created = enqueue(
            conn,
            args.kind,
            json.loads(args.payload) if args.payload else {},
            dedupe_key=args.dedupe_key,
            priority=args.priority,
        )
    print(json.dumps({"enqueued": created, "kind": args.kind}))
    return 0


def _cmd_tick(args) -> int:
    """One work cycle: recover leases, claim due jobs, run them, exit.

    This is the only thing that runs in production: every 30 minutes between
    09:00 and 23:00, from a scheduled task. It is deliberately short-lived: a
    cancelled run loses nothing, because every story's progress is a row status,
    not process memory. Everything it decides is written to
    logs/tick-YYYYMMDD.log, so an overnight failure leaves a trace.
    """
    settings = get_settings()
    ran = 0
    failed = 0
    llm_used = 0
    llm_budget = max(0, int(getattr(args, "llm_budget", 12)))
    quota_hit = False

    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    log_path = log_dir / f"tick-{datetime.date.today().isoformat()}.log"

    def emit(obj: dict) -> None:
        line = json.dumps(obj, ensure_ascii=False, default=str)
        print(line)
        try:
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError:
            pass  # logging must never stop the pipeline

    emit({"tick": "start", "worker": settings.worker_id, "note": args.note or "tick"})

    if not _acquire_tick_lock(settings):
        emit({"tick": "skipped", "reason": "another tick is running"})
        return 0

    if not args.no_discover:
        from .discovery import run_discovery

        with connection(settings) as conn:
            emit({"discovery": run_discovery(conn, settings)})

    with connection(settings) as conn:
        requeued = requeue_stale(conn, settings.job_lease_seconds)
        revived = reset_orphan_story_status(conn)
        heartbeat(conn, settings.worker_id, note=args.note or "tick")
        for story in revived:
            kind = "research" if story["status"] == "discovered" else "write"
            enqueue(conn, kind, {"story_id": str(story["id"])})
    if requeued:
        emit({"requeued_stale": requeued})
    if revived:
        emit({"revived_orphan_stories": len(revived)})

    # Prune old operational rows so tables don't grow forever.
    with connection(settings) as conn:
        pruned = prune_retention(conn)
    if any(pruned.values()):
        emit({"pruned_retention": pruned})

    # Each stage enqueues the next one (research -> write -> review -> render ->
    # publish). Claiming only once per tick means a single story takes five
    # half-hour ticks to reach Telegram, so drain until the ready queue is empty
    # (or the pass budget is spent) inside this tick.
    total_claimed = 0
    passes = max(1, int(getattr(args, "passes", 6)))
    for _pass_no in range(passes):
        # Stop spending when the LLM budget is exhausted for this tick. Render
        # and publish are free, but an empty queue means nothing to render or
        # publish anyway.
        if llm_used >= llm_budget:
            emit({"tick": "llm_budget_exhausted", "budget": llm_budget})
            break
        with connection(settings) as conn:
            jobs = claim_jobs(conn, settings.worker_id, args.limit)
        if not jobs:
            break
        total_claimed += len(jobs)

        for job in jobs:
            handler = HANDLERS.get(job["kind"])
            with connection(settings) as conn:
                try:
                    if handler is None:
                        raise LookupError(f"no handler registered for kind {job['kind']!r}")
                    handler(conn, job["payload"])
                    finish_job(conn, job["id"])
                    ran += 1
                    emit({"job": str(job["id"]), "kind": job["kind"], "status": "done"})
                    if job["kind"] in LLM_KINDS:
                        llm_used += 1
                except Exception as exc:  # noqa: BLE001 - a bad story must not stop the tick
                    from .llm import QuotaError
                    if isinstance(exc, QuotaError):
                        quota_hit = True
                        # Park, don't burn attempts. Provider budget resets later, and
                        # the job must stay 'pending' so the next tick can claim it.
                        conn.execute(
                            """UPDATE jobs SET status='pending', locked_by=NULL, locked_at=NULL,
                               run_after=now() + make_interval(secs => %s),
                               last_error=%s WHERE id=%s""",
                            (settings.quota_park_seconds, f"parked(quota): {exc}"[:500], job["id"]),
                        )
                        emit({"job": str(job["id"]), "kind": job["kind"], "status": "parked"})
                        # A provider said 429/503: don't keep burning the LLM budget
                        # or hammering the provider in this same tick.
                        if llm_used >= llm_budget:
                            emit({"tick": "llm_budget_exhausted", "budget": llm_budget})
                            break
                        quota_hit = True
                        # break the inner loop so we stop claiming on this pass;
                        # the outer loop will stop on the next quota hit anyway.
                        continue
                    failed += 1
                    # The connection autocommits, so there is no aborted transaction
                    # to clear; the failure itself is what has to be recorded.
                    state = fail_job(conn, job, f"{type(exc).__name__}: {exc}", settings)
                    emit(
                        {
                            "job": str(job["id"]),
                            "kind": job["kind"],
                            "status": state,
                            "error": f"{type(exc).__name__}: {exc}"[:400],
                        }
                    )
                    if args.verbose:
                        traceback.print_exc()
        if quota_hit and llm_used >= llm_budget:
            break

    emit({"claimed": total_claimed, "ok": ran, "failed": failed})

    # Quiet failure is the worst failure: tell the operator when the pipeline
    # has stopped producing cards or jobs are dying.
    try:
        from .alerts import daily_digest, maybe_alert

        with connection(settings) as conn:
            alerts = maybe_alert(conn, settings)
            digest = daily_digest(conn, settings)
        if alerts:
            emit({"alerts": alerts})
        if digest:
            emit({"daily_digest": digest})
    except Exception:  # noqa: BLE001 - alerting must never break a tick
        pass

    return 0 if failed == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="newsroom", description=__doc__)
    parser.add_argument("--version", action="version", version=f"newsroom {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("migrate", help="apply pending db/migrations/*.sql").set_defaults(
        func=_cmd_migrate
    )
    sub.add_parser("heartbeat", help="write one heartbeat row").set_defaults(func=_cmd_heartbeat)

    tick = sub.add_parser("tick", help="recover leases, claim and run due jobs, exit")
    tick.add_argument("--limit", type=int, default=get_settings().job_batch)
    tick.add_argument(
        "--passes",
        type=int,
        default=6,
        help="drain up to N batches in this tick so a story can finish end-to-end",
    )
    tick.add_argument(
        "--llm-budget",
        type=int,
        default=12,
        help="max LLM-calling jobs (research/write/review/verify) per tick",
    )
    tick.add_argument("--note", default="")
    tick.add_argument("-v", "--verbose", action="store_true")
    tick.add_argument(
        "--no-discover", action="store_true", help="skip the discovery phase of this tick"
    )
    tick.set_defaults(func=_cmd_tick)

    enq = sub.add_parser("enqueue", help="add a job by hand (debugging)")
    enq.add_argument("kind")
    enq.add_argument("--payload", default="")
    enq.add_argument("--dedupe-key", default=None)
    enq.add_argument("--priority", type=int, default=100)
    enq.set_defaults(func=_cmd_enqueue)
    sub.add_parser("seed-sources", help="insert default configured sources").set_defaults(
        func=_cmd_seed_sources
    )
    disc = sub.add_parser("discover", help="run discovery once and print stats")
    disc.add_argument("--force", action="store_true", help="ignore the per-source schedule")
    disc.set_defaults(func=_cmd_discover)

    res = sub.add_parser("research", help="research the newest unprocessed stories")
    res.add_argument("--limit", type=int, default=3)
    res.set_defaults(func=_cmd_research)

    wr = sub.add_parser("write", help="generate Bengali drafts for verified stories")
    wr.add_argument("--limit", type=int, default=2)
    wr.set_defaults(func=_cmd_write)

    rn = sub.add_parser("render", help="render a draft card to PNG")
    rn.add_argument("--draft-id")
    rn.add_argument("--limit", type=int, default=1)
    rn.set_defaults(func=_cmd_render)

    pub = sub.add_parser("publish", help="publish an approved story (provider from settings)")
    pub.add_argument("--story-id", required=True)
    pub.set_defaults(func=_cmd_publish)

    tg = sub.add_parser(
        "publish-telegram", help="publish an approved story to Telegram"
    )
    tg.add_argument("--story-id", required=True)
    tg.set_defaults(func=_cmd_publish_telegram)
    return parser


def main(argv: list[str] | None = None) -> int:
    # Bengali appears in logs and in error messages from article text.
    # A Windows console defaults to cp1252 and would raise on print.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
