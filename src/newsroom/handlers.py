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


def _write(conn: psycopg.Connection, payload: dict) -> None:
    from .config import get_settings
    from .writing import run_write

    run_write(conn, get_settings(), payload["story_id"])


def _review(conn: psycopg.Connection, payload: dict) -> None:
    from .config import get_settings
    from .writing import run_review

    run_review(conn, get_settings(), payload["draft_id"])


def _render(conn: psycopg.Connection, payload: dict) -> None:
    from .config import get_settings
    from .renderer import run_render

    run_render(conn, get_settings(), payload["draft_id"])


def _publish(conn: psycopg.Connection, payload: dict) -> None:
    from .config import get_settings
    settings = get_settings()
    # PUBLISH_ENABLED is the one switch that stops the channel without touching
    # code. Off means the job completes and nothing is sent.
    if not settings.publish_enabled:
        return
    if settings.publish_provider == "telegram":
        from .publisher_telegram import run_publish
    else:
        from .publisher import run_publish

    run_publish(conn, settings, payload["story_id"])


HANDLERS: dict[str, Handler] = {
    "noop": _noop,
    "research": _research,
    "write": _write,
    "review": _review,
    "render": _render,
    "publish": _publish,
}
