"""Blood Browser fetcher.

Blood Browser (https://bloodbrowser.context.dev) is a from-scratch engine in
one ~26 MB binary: ~28 MiB and 3.8 s per 933-page crawl against headless
Chromium's ~964 MiB and 14 s. It has no Windows build, so it runs under WSL
locally and on ubuntu-latest in CI.

Deliberately NOT used for rendering the published PNG: its own limitations
page says CSS/layout are incomplete and line breaks shift with font
availability, which is exactly the failure mode Bengali typesetting cannot
have. See docs/DECISIONS.md.
"""

from __future__ import annotations

import shutil
import subprocess


class BloodFetcher:
    name = "blood"

    def __init__(self, binary: str = "blood-browser", timeout: float = 45.0) -> None:
        self.binary = binary
        self.timeout = timeout
        if shutil.which(binary) is None:
            raise RuntimeError(
                f"{binary} not found on PATH. Inside WSL: "
                "curl -fsSL https://raw.githubusercontent.com/context-dot-dev/"
                "blood-browser/main/install.sh | sh"
            )

    def get(self, url: str, *, timeout: float | None = None) -> str:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [self.binary, "html", url],
            capture_output=True,
            text=True,
            timeout=timeout or self.timeout,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"blood-browser failed ({proc.returncode}): {proc.stderr[:500]}")
        return proc.stdout
