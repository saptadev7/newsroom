"""Chromium fetcher, for pages that truly need a full engine.

Installed only in jobs that opt in: `playwright install --with-deps chromium`
costs ~200 MB and two minutes, so the research tick does not pay for it.
"""

from __future__ import annotations


class PlaywrightFetcher:
    name = "playwright"

    def __init__(self, timeout: float = 45.0) -> None:
        self.timeout = timeout

    def get(self, url: str, *, timeout: float | None = None) -> str:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError(
                "playwright is not installed; run: pip install playwright && "
                "playwright install --with-deps chromium"
            ) from exc

        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            try:
                page = browser.new_page()
                page.goto(
                    url,
                    timeout=(timeout or self.timeout) * 1000,
                    wait_until="domcontentloaded",
                )
                return page.content()
            finally:
                browser.close()
