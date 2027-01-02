"""Operational alerts sent to the operator, never to the public channel.

A newsroom that goes quiet is indistinguishable from a newsroom that is idle,
so the tick itself reports the conditions a human would otherwise discover by
asking "where are the cards?":

* no card published for three hours inside the tick window,
* dead jobs from the last hour.

Alerts are throttled to one per hour and only fire while the scheduled window
is open. Every failure here is swallowed: sending an alert must never break a
tick.
"""

from __future__ import annotations

import datetime
import json

import httpx

from .config import Settings

WINDOW_START_MIN = 3 * 60 + 30   # 03:30 UTC = 09:00 IST
WINDOW_END_MIN = 17 * 60 + 30    # 17:30 UTC = 23:00 IST
NO_CARD_MINUTES = 180
ALERT_THROTTLE_MINUTES = 60
LAST_ALERT_KEY = "last_alert_at"


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def window_open(now: datetime.datetime | None = None) -> bool:
    now = now or _utc_now()
    minutes = now.hour * 60 + now.minute
    return WINDOW_START_MIN <= minutes <= WINDOW_END_MIN


def collect_issues(conn, now: datetime.datetime | None = None) -> list[str]:
    """Return the human-readable problems worth waking the operator for."""
    now = now or _utc_now()
    if not window_open(now):
        return []

    issues: list[str] = []
    row = conn.execute(
        "SELECT max(published_at) AS last FROM publications WHERE status = 'published'"
    ).fetchone()
    last = row["last"] if row else None
    if last is None:
        issues.append("no card has ever been published")
    else:
        age_min = int((now - last).total_seconds() / 60)
        if age_min > NO_CARD_MINUTES:
            issues.append(f"no card published in {age_min} min")

    dead = conn.execute(
        "SELECT count(*) AS n FROM jobs "
        "WHERE status = 'dead' AND updated_at >= now() - interval '1 hour'"
    ).fetchone()["n"]
    if dead:
        issues.append(f"{dead} job(s) went dead in the last hour")
    return issues


def _read_last_alert(conn) -> datetime.datetime | None:
    row = conn.execute(
        "SELECT value FROM settings WHERE key = %s", (LAST_ALERT_KEY,)
    ).fetchone()
    if not row:
        return None
    value = row["value"]
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return None
    if isinstance(value, dict):
        value = value.get("at")
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=datetime.UTC)


def _send(settings: Settings, text: str) -> bool:
    token = (settings.telegram_bot_token or "").strip()
    chat = (settings.telegram_admin_chat_id or "").strip()
    if not token or not chat:
        return False
    try:
        response = httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat, "text": text, "disable_web_page_preview": True},
            timeout=20.0,
        )
        return response.status_code == 200
    except httpx.HTTPError:
        return False


def maybe_alert(conn, settings: Settings, now: datetime.datetime | None = None) -> list[str] | None:
    """Send one throttled alert if the pipeline needs attention. Never raises."""
    if not (settings.telegram_admin_chat_id or "").strip():
        return None
    now = now or _utc_now()
    try:
        if not window_open(now):
            return None
        last_alert = _read_last_alert(conn)
        if last_alert and (now - last_alert).total_seconds() < ALERT_THROTTLE_MINUTES * 60:
            return None
        issues = collect_issues(conn, now)
        if not issues:
            return None
        text = "⚠️ Newsroom needs attention\n\n" + "\n".join(f"• {i}" for i in issues)
        if not _send(settings, text):
            return None
        conn.execute(
            """INSERT INTO settings (key, value, updated_at)
               VALUES (%s, %s::jsonb, now())
               ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()""",
            (LAST_ALERT_KEY, json.dumps({"at": now.isoformat()})),
        )
        return issues
    except Exception:  # noqa: BLE001 - alerting must never break a tick
        return None
