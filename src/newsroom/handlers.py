"""Job kind to handler registry.

Each phase adds handlers here. A handler receives an open connection and the
job payload, and is responsible for its own state transitions - the tick only
decides done/retry.
"""

from __future__ import annotations

from collections.abc import Callable

import psycopg

Handler = Callable[[psycopg.Connection, dict], None]


def _noop(_conn: psycopg.Connection, _payload: dict) -> None:
    """Phase 0 smoke test: proves the queue, lease and retry path all work."""
    return None


def _research(conn: psycopg.Connection, payload: dict) -> None:
    from .config import get_settings
    from .research import run_research

    run_research(conn, get_settings(), payload["story_id"])


HANDLERS: dict[str, Handler] = {
    "noop": _noop,
    "research": _research,
}
