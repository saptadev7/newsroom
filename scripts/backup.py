"""Export key newsroom tables to JSON (backup artifact, no pg_dump needed)."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from newsroom.config import get_settings
from newsroom.db import connection

TABLES = [
    "sources", "stories", "research_reports", "verification_claims",
    "content_drafts", "editorial_reviews", "generated_images", "publications", "jobs",
]

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    out = Path("out") / "backups"
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    payload = {"exported_at": stamp, "tables": {}}
    with connection(get_settings()) as conn:
        for t in TABLES:
            rows = conn.execute(f"SELECT * FROM {t} ORDER BY 1 DESC LIMIT 5000").fetchall()  # noqa: S608
            payload["tables"][t] = [dict(r) for r in rows]
    path = out / f"backup-{stamp}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps({"path": str(path), "tables": {k: len(v) for k, v in payload["tables"].items()}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
