"""Operational alert conditions: window gating and issue detection."""

from __future__ import annotations

import datetime

from newsroom.alerts import collect_issues, window_open


class _Cursor:
    def __init__(self, row):
        self._row = row

    def fetchone(self):
        return self._row


class _Conn:
    def __init__(self, last_published, dead=0):
        self.last_published = last_published
        self.dead = dead

    def execute(self, query, params=None):
        if "max(published_at)" in query:
            return _Cursor({"last": self.last_published})
        if "count(*) AS n FROM jobs" in query:
            return _Cursor({"n": self.dead})
        return _Cursor(None)


def _utc(hour, minute=0):
    return datetime.datetime(2027, 1, 2, hour, minute, tzinfo=datetime.UTC)


def test_window_is_closed_outside_office_hours():
    assert window_open(_utc(2)) is False
    assert window_open(_utc(18)) is False
    assert window_open(_utc(9)) is True


def test_no_issues_when_a_card_is_recent():
    now = _utc(12)
    conn = _Conn(last_published=now - datetime.timedelta(minutes=20))
    assert collect_issues(conn, now) == []


def test_stale_card_and_dead_jobs_are_reported():
    now = _utc(12)
    conn = _Conn(last_published=now - datetime.timedelta(hours=4), dead=2)
    issues = collect_issues(conn, now)
    assert any("no card" in i for i in issues)
    assert any("dead" in i for i in issues)


def test_no_issues_outside_the_window():
    now = _utc(2)
    conn = _Conn(last_published=None, dead=5)
    assert collect_issues(conn, now) == []
