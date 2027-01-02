"""Telegram publisher - sends rendered news cards to a Telegram chat.

No image hosting needed: Telegram's sendPhoto accepts the PNG file directly.
Publishing requires TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID. Without them, the
job fails with a clear error and is parked for retry - never silently posts.
"""

from __future__ import annotations

from datetime import UTC
from pathlib import Path

import httpx

from .config import Settings
from .renderer import render_card_to_file
from .research import (
    _topic_duplicate_check,
)


class PublishError(RuntimeError):
    pass


def _esc(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _require_creds(settings: Settings) -> tuple[str, str]:
    token = (settings.telegram_bot_token or "").strip()
    chat_id = (settings.telegram_chat_id or "").strip()
    if not token or not chat_id:
        raise PublishError("missing TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID (publishing parked)")
    return token, chat_id


def run_publish(conn, settings: Settings, story_id: str) -> dict:
    row = conn.execute(
        """SELECT s.id, s.status, s.canonical_url,
                  d.id AS draft_id, d.headline, d.dek, d.body_paragraphs,
                  r.confirmed_facts, r.official_statements, r.summary_english,
                  g.id AS image_id, g.path, g.public_url,
                  d.sources
           FROM stories s
           JOIN content_drafts d ON d.story_id=s.id AND d.status='approved'
           JOIN research_reports r ON r.story_id=s.id
           LEFT JOIN generated_images g ON g.draft_id=d.id AND g.status='passed'
           WHERE s.id=%s
           ORDER BY d.version DESC, g.created_at DESC LIMIT 1""",
        (story_id,),
    ).fetchone()
    if not row:
        exists = conn.execute("SELECT 1 AS x FROM stories WHERE id=%s", (story_id,)).fetchone()
        if not exists:
            return {"skipped": "story no longer exists", "story_id": str(story_id)}
        raise PublishError(f"no approved draft/image for story {story_id}")
    if row["status"] not in ("approved", "image_generated", "awaiting_approval"):
        raise PublishError(f"story status {row['status']} is not publishable")

    if not settings.publish_enabled:
        conn.execute(
            "UPDATE stories SET status='publishing_blocked' WHERE id=%s", (story_id,)
        )
        raise PublishError("publish_enabled is off; story set to publishing_blocked")

    # Publish only once per publish_interval_minutes, even though ticks run
    # every 30 min. Park the job for the remaining interval so it retries later.
    last_pub = conn.execute(
        """SELECT published_at FROM publications
           WHERE status = 'published'
           ORDER BY published_at DESC LIMIT 1""",
    ).fetchone()
    if last_pub:
        from datetime import datetime, timedelta
        last_pub_at = last_pub["published_at"]
        if last_pub_at.tzinfo is None:
            last_pub_at = last_pub_at.replace(tzinfo=UTC)
        interval = timedelta(minutes=settings.publish_interval_minutes)
        next_allowed = last_pub_at + interval
        if datetime.now(UTC) < next_allowed:
            wait_seconds = int((next_allowed - datetime.now(UTC)).total_seconds())
            conn.execute(
                """UPDATE jobs
                   SET status='pending', locked_by=NULL, locked_at=NULL,
                       run_after=now() + make_interval(secs => %s),
                       last_error=NULL
                   WHERE kind='publish' AND payload->>'story_id' = %s
                     AND status='running'""",
                (wait_seconds, str(story_id)),
            )
            return {
                "skipped": "publish_interval",
                "story_id": str(story_id),
                "retry_in_seconds": wait_seconds,
            }

    # One story, one post. A re-run after a lost reply must not double-post.
    already = conn.execute(
        """SELECT media_id FROM publications
           WHERE story_id = %s AND status = 'published'
           ORDER BY published_at DESC LIMIT 1""",
        (story_id,),
    ).fetchone()
    if already:
        # A re-processed story can sit at image_generated even though a card was
        # already sent. Heal the status so it stops looking stuck.
        conn.execute("UPDATE stories SET status='published' WHERE id=%s", (story_id,))
        return {
            "skipped": "already published",
            "story_id": str(story_id),
            "media_id": already["media_id"],
        }

    # Pre-publish duplicate check: if a card on the same topic was already sent
    # in the last 2 days, archive instead of posting a duplicate card.
    dup_of = _topic_duplicate_check(
        conn, settings, story_id, row["headline"],
        row["confirmed_facts"], row["official_statements"],
    )
    if dup_of:
        conn.execute(
            """UPDATE stories SET status = 'archived', relevance_score = 0
               WHERE id = %s""",
            (story_id,),
        )
        return {
            "skipped": "duplicate event",
            "duplicate_of": dup_of,
            "story_id": str(story_id),
        }

    # Last line of defense: even a draft approved before the language gate
    # existed must pass the deterministic gate at publish time.
    from .gate import evaluate_gate

    gate = evaluate_gate(
        {
            "headline": row["headline"],
            "dek": row["dek"] or "",
            "body_paragraphs": row["body_paragraphs"],
        },
        {
            "confirmed_facts": row["confirmed_facts"],
            "official_statements": row["official_statements"],
            "summary_english": row["summary_english"],
        },
    )
    if not gate["ok"]:
        conn.execute(
            "UPDATE content_drafts SET status='revision_required' WHERE id=%s",
            (row["draft_id"],),
        )
        conn.execute(
            "UPDATE stories SET status='revision_required' WHERE id=%s", (story_id,)
        )
        return {
            "blocked": "language_gate",
            "story_id": str(story_id),
            "reasons": gate["reasons"],
        }

    token, chat_id = _require_creds(settings)

    caption = (
        f"<b>{_esc(row['headline'])}</b>\n\n"
        f"{_esc(row['dek'] or '')}\n\n"
        f"{_esc(' '.join(row['body_paragraphs'][:2]) if row['body_paragraphs'] else '')}\n\n"
        f"📰 <a href=\"{_esc(row['canonical_url'] or '')}\">Source</a>"
    )[:1024]
    files: dict[str, tuple[str, bytes, str] | tuple[str, str, str]] = {}

    # Attach the rendered PNG if we have a local file.
    image_path = row["path"]
    p = Path(image_path) if image_path else None
    if p and not p.exists():
        # Rendered on another machine: re-create the card locally so we can
        # attach the image instead of falling back to text-only.
        sources_raw = row.get("sources") or "[]"
        if isinstance(sources_raw, str):
            import json as _json

            try:
                sources_raw = _json.loads(sources_raw)
            except Exception:
                sources_raw = []
        source_url = str(sources_raw[0]) if sources_raw else ""
        body = row["body_paragraphs"]
        if isinstance(body, str):
            import json as _json

            body = _json.loads(body)
        out = Path("out") / "renders" / f"{row['story_id']}-{row['draft_id']}.png"
        render_card_to_file(
            row["headline"],
            row["dek"] or "",
            body,
            source_url,
            out,
        )
        # Try to get a public URL too (Telegraph/R2) for cross-machine sharing.
        from .renderer import upload_render

        public_url = upload_render(out, f"renders/{out.name}", settings) or None
        conn.execute(
            """UPDATE generated_images
               SET path=%s, public_url=COALESCE(%s, public_url)
               WHERE id=%s""",
            (str(out), public_url, row["image_id"]),
        )
        image_path = str(out)
        p = Path(image_path)

    if p and p.exists():
        files["photo"] = (p.name, p.read_bytes(), "image/png")

    if files:
        r = httpx.post(
            f"https://api.telegram.org/bot{token}/sendPhoto",
            data={"chat_id": chat_id, "caption": caption, "parse_mode": "HTML"},
            files=files,
            timeout=60.0,
        )
    elif row["public_url"]:
        # Local PNG missing (rendered on another machine): send by public URL.
        r = httpx.post(
            f"https://api.telegram.org/bot{token}/sendPhoto",
            data={
                "chat_id": chat_id,
                "photo": row["public_url"],
                "caption": caption,
                "parse_mode": "HTML",
            },
            timeout=60.0,
        )
    else:
        # No local PNG and no public URL: still publish the headline as text.
        r = httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data={"chat_id": chat_id, "text": caption, "parse_mode": "HTML"},
            timeout=60.0,
        )
    if r.status_code >= 400:
        raise PublishError(f"telegram send error {r.status_code}: {r.text[:300]}")
    result = r.json()
    if not result.get("ok"):
        raise PublishError(f"telegram send not ok: {r.text[:300]}")
    message = result["result"]
    media_id = str(message["message_id"])

    conn.execute(
        """INSERT INTO publications
               (story_id, draft_id, image_id, provider, media_id, status, published_at)
           VALUES (%s,%s,%s,'telegram',%s,'published',now())
           ON CONFLICT (draft_id) DO UPDATE
           SET media_id=EXCLUDED.media_id, status='published', published_at=now()""",
        (story_id, row["draft_id"], row["image_id"], media_id),
    )
    conn.execute("UPDATE stories SET status='published' WHERE id=%s", (story_id,))
    return {"story_id": str(story_id), "media_id": media_id, "chat_id": chat_id}
