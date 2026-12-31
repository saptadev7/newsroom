"""Plain HTTP fetching. No JavaScript, no browser, no dependencies beyond httpx."""

from __future__ import annotations

import httpx

USER_AGENT = (
    "NewsroomBot/0.1 (+https://github.com/saptadev7/newsroom) "
    "honouring robots.txt and rate limits"
)


class HttpFetcher:
    name = "http"

    def __init__(self, timeout: float = 30.0) -> None:
        self._client = httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "en,bn;q=0.9"},
        )

    def get(self, url: str, *, timeout: float | None = None) -> str:
        response = self._client.get(url, timeout=timeout or 30.0)
        response.raise_for_status()
        return response.text

    def close(self) -> None:
        self._client.close()
