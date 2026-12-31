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


HANDLERS: dict[str, Handler] = {
    "noop": _noop,
}
