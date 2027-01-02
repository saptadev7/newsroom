"""Live newsroom pipeline monitor.

Shows where the pipeline is stuck and why the last tick did not produce a card:
- queue depth, due jobs, stalled/running/dead jobs with errors
- stories stuck in intermediate statuses with no live job (orphaned)
- recent drafts with review verdicts and exact gate/reviewer failures
- recent Telegram publications (last card time)
- tick schedule window (03:30-17:30 UTC every 30 min) and overall health verdict

Usage:
    uv run python scripts/monitor.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, time, timezone

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from newsroom.config import get_settings
from newsroom.db import connection

UTC = timezone.utc
HEARTBEAT_STALE_MINUTES = 45


def _fmt(dt) -> str:
    if dt is None:
        return "—"
    try:
        return dt.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%SZ")
    except Exception:
        return str(dt)


def _ago(dt) -> str:
    if dt is None:
        return "never"
    try:
        delta = datetime.now(UTC) - dt.astimezone(UTC)
    except Exception:
        return "?"
    total = int(delta.total_seconds())
    if total < 60:
        return f"{total}s ago"
    if total < 3600:
        return f"{total // 60}m ago"
    return f"{total // 3600}h ago"


def main() -> int:
    settings = get_settings()
    issues: list[str] = []
    now = datetime.now(UTC)

    with connection(settings) as c:
        # --- heartbeat / workers ---
        hb = c.execute(
            "SELECT worker, last_seen, note FROM heartbeat ORDER BY last_seen DESC LIMIT 5"
        ).fetchall()
        stale_workers = [
            r for r in hb
            if r["last_seen"] and now - r["last_seen"].astimezone(UTC) > timedelta(minutes=HEARTBEAT_STALE_MINUTES)
        ]

        # --- jobs ---
        by_status = c.execute(
            "SELECT status, count(*) AS n FROM jobs GROUP BY status ORDER BY n DESC"
        ).fetchall()
        by_kind = c.execute(
            "SELECT kind, status, count(*) AS n FROM jobs GROUP BY kind, status ORDER BY kind, status"
        ).fetchall()
        due = c.execute(
            """SELECT kind, count(*) AS n FROM jobs
               WHERE status='pending' AND run_after <= now() GROUP BY kind ORDER BY n DESC"""
        ).fetchall()
        running = c.execute(
            """SELECT kind, locked_by, locked_at, attempts, last_error
               FROM jobs WHERE status='running'
               ORDER BY locked_at ASC LIMIT 10"""
        ).fetchall()
        stale_running = [
            r for r in running
            if r["locked_at"] and now - r["locked_at"].astimezone(UTC) > timedelta(minutes=15)
        ]
        dead = c.execute(
            """SELECT kind, last_error FROM jobs
               WHERE status='dead' ORDER BY updated_at DESC LIMIT 8"""
        ).fetchall()

        # --- stories ---
        story_status = c.execute(
            "SELECT status, count(*) AS n FROM stories WHERE merged_into IS NULL GROUP BY status ORDER BY n DESC"
        ).fetchall()
        stuck = c.execute(
            """SELECT s.id, s.status, s.title,
                      (j.kind) AS job_kind, j.status AS job_status
               FROM stories s
               LEFT JOIN jobs j ON j.payload->>'story_id' = s.id::text
                                 AND j.status IN ('pending','running')
               WHERE s.status IN ('researching','writing_pending','editorial_review','revision_required')
                 AND j.id IS NULL
               ORDER BY s.updated_at DESC LIMIT 10"""
        ).fetchall()

        # --- drafts / reviews ---
        drafts = c.execute(
            """SELECT d.id, d.status, d.version, d.headline,
                      r.verdict, r.checks, r.feedback, r.created_at AS reviewed_at
               FROM content_drafts d
               LEFT JOIN LATERAL (
                   SELECT * FROM editorial_reviews er
                   WHERE er.draft_id = d.id ORDER BY er.created_at DESC LIMIT 1
               ) r ON true
               ORDER BY d.created_at DESC LIMIT 10"""
        ).fetchall()

        # --- publications ---
        pubs = c.execute(
            """SELECT p.story_id, p.media_id, p.provider, p.published_at, s.title
               FROM publications p
               JOIN stories s ON s.id = p.story_id
               WHERE p.status='published'
               ORDER BY p.published_at DESC LIMIT 5"""
        ).fetchall()
        last_pub = pubs[0]["published_at"] if pubs else None

        # --- tick schedule context ---
        utc_now = now
        start = time(3, 30)
        end = time(17, 30)
        t = utc_now.time()
        tick_window = start <= t <= end
        minutes_past = utc_now.hour * 60 + utc_now.minute
        next_total = ((minutes_past // 30) + 1) * 30
        next_hour, next_min = divmod(next_total, 60)
        if next_hour == 24:
            next_tick = (utc_now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            next_tick = utc_now.replace(hour=next_hour, minute=next_min, second=0, microsecond=0)

    print("===== Hindu Watch live pipeline monitor =====")
    print(f"now (UTC): {now:%Y-%m-%d %H:%M:%S}")
    print(f"tick window (03:30-17:30 UTC): {'OPEN' if tick_window else 'CLOSED'}")
    print(f"next scheduled tick: ~{next_tick:%H:%M} UTC")
    print()

    print("---- jobs by status ----")
    if by_status:
        for r in by_status:
            print(f"  {r['status']:12} {r['n']}")
    else:
        print("  (none)")
    print("\n---- jobs by kind/status ----")
    if by_kind:
        for r in by_kind:
            print(f"  {r['kind']:14} {r['status']:10} {r['n']}")
    else:
        print("  (none)")
    if due:
        print("\n---- due now (claimable) ----")
        for r in due:
            print(f"  {r['kind']:14} {r['n']}")
    else:
        print("\n---- due now: none ----")
    print(f"\n---- next pending (earliest run_after) ----")
    print("  (see scripts/queue_depth.py for exact times)")

    print("\n---- workers / heartbeat ----")
    if hb:
        for r in hb:
            flag = " STALE" if r in stale_workers else ""
            print(f"  {str(r['worker'])[:40]:42} {_fmt(r['last_seen'])}  {r['note']}{flag}")
    else:
        print("  (no heartbeat rows)")
    if stale_workers:
        issues.append(f"{len(stale_workers)} stale worker heartbeat(s)")

    print("\n---- running / stalled jobs ----")
    if running:
        for r in running:
            flag = " STALLED (>15m)" if r in stale_running else ""
            err = f" | last_error: {r['last_error'][:120]}" if r["last_error"] else ""
            print(f"  {r['kind']:14} locked_by={r['locked_by']} attempts={r['attempts']} since {_fmt(r['locked_at'])}{flag}{err}")
    else:
        print("  (none running)")
    if stale_running:
        issues.append(f"{len(stale_running)} job(s) running >15m (likely dead lease)")

    print("\n---- dead jobs (recent) ----")
    if dead:
        for r in dead:
            print(f"  {r['kind']:14} | {str(r['last_error'])[:160]}")
    else:
        print("  (none)")

    print("\n---- stories by status ----")
    if story_status:
        for r in story_status:
            print(f"  {str(r['status'])[:22]:24} {r['n']}")
    else:
        print("  (none)")
    if stuck:
        issues.append(f"{len(stuck)} story(ies) stuck with no live job")
        print("\n---- stuck stories (no pending/running job) ----")
        for r in stuck:
            print(f"  {str(r['id'])[:8]}  {r['status']:22}  {r['title'][:60]}")

    print("\n---- recent drafts + reviews ----")
    if drafts:
        for d in drafts:
            fb = d["feedback"]
            fb_s = json.dumps(fb, ensure_ascii=False) if fb else ""
            checks = d["checks"]
            print(f"  v{d['version']}  draft={d['status']:16} verdict={str(d['verdict']):14} reviewed={_ago(d['reviewed_at'])}")
            print(f"     {str(d['headline'])[:90]}")
            if checks:
                print(f"     checks={checks}")
            if fb_s:
                print(f"     feedback={fb_s[:220]}")
    else:
        print("  (no drafts)")

    print("\n---- recent publications (Telegram) ----")
    if pubs:
        for p in pubs:
            print(f"  {_fmt(p['published_at'])}  msg {p['media_id']}  {str(p['title'])[:60]}")
        print(f"\nlast card published: {_ago(last_pub)}")
    else:
        print("  (none ever)")

    print("\n===== health =====")
    if issues:
        print("DEGRADED:")
        for i in issues:
            print(f"  - {i}")
        return 1
    print("OK - pipeline idle, nothing stuck")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
