"""Pluggable page fetching.

Phase 2 fills these in. The point of the abstraction is that research never
depends on a browser being installed: `http` is enough for RSS and most
articles, `blood` is the fast/low-memory engine, `playwright` is Chromium for
pages that genuinely need it.
"""

from __future__ import annotations

from typing import Protocol


class Fetcher(Protocol):
    name: str

    def get(self, url: str, *, timeout: float = 30.0) -> str:
        """Return the page body (HTML or text). Raise on failure."""
        ...


def make_fetcher(kind: str) -> Fetcher:
    if kind == "http":
        from .http import HttpFetcher

        return HttpFetcher()
    if kind == "blood":
        from .blood import BloodFetcher

        return BloodFetcher()
    if kind == "playwright":
        from .playwright import PlaywrightFetcher

        return PlaywrightFetcher()
    raise ValueError(f"unknown fetcher {kind!r}; expected http, blood or playwright")
