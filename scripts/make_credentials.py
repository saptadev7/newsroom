"""Create the dashboard's local credentials once, and print the password once.

The password is generated, not chosen, so it is not a guessable word. It lives
in apps/web/.env.local for development and in a Worker secret in production.
"""

from __future__ import annotations

import secrets
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_ROOT = ROOT / ".env"
ENV_WEB = ROOT / "apps" / "web" / ".env.local"

ALPHABET = string.ascii_letters + string.digits


def main() -> int:
    database_url = ""
    if ENV_ROOT.exists():
        for line in ENV_ROOT.read_text(encoding="utf-8").splitlines():
            if line.startswith("DATABASE_URL="):
                database_url = line.split("=", 1)[1].strip()
    if not database_url:
        print("no DATABASE_URL in .env")
        return 2

    if ENV_WEB.exists() and "--force" not in sys.argv:
        print(f"{ENV_WEB} already exists; use --force to rewrite")
        return 0

    session_secret = secrets.token_urlsafe(48)
    password = "".join(secrets.choice(ALPHABET) for _ in range(16))

    ENV_WEB.write_text(
        f"DATABASE_URL={database_url}\n"
        f"SESSION_SECRET={session_secret}\n"
        f"ADMIN_PASSWORD={password}\n",
        encoding="utf-8",
    )
    print(f"wrote {ENV_WEB}")
    print(f"ADMIN_PASSWORD={password}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
