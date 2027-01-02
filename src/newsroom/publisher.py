"""Instagram publisher (Meta Graph API) - safe scaffold.

No credentials => job fails with a clear error (retriable/parked by operator), never posts.
Publishing requires: META_GRAPH_TOKEN, IG_BUSINESS_ACCOUNT_ID, and an approved story+render.
"""

from __future__ import annotations

import httpx

from .config import Settings
from .research import (
    _topic_duplicate_check,
)


class PublishError(RuntimeError):
    pass


def _require_creds(settings: Settings) -> tuple[str, str]:
    token = (settings.meta_graph_token or "").strip()
    ig = (settings.ig_business_account_id or "").strip()
    if not token or not ig:
        raise PublishError("missing META_GRAPH_TOKEN / IG_BUSINESS_ACCOUNT_ID (publishing parked)")
    return token, ig


def run_publish(conn, settings: Settings, story_id: str) -> dict:
    row = conn.execute(
        """SELECT s.id, s.status, d.id AS draft_id, d.headline, d.dek, d.body_paragraphs,
                  r.confirmed_facts, r.official_statements, r.summary_english,
                  g.id AS image_id, g.public_url, g.path
           FROM stories s
           JOIN content_drafts d ON d.story_id=s.id AND d.status='approved'
           JOIN research_reports r ON r.story_id=s.id
           LEFT JOIN generated_images g ON g.draft_id=d.id AND g.status='passed'
           WHERE s.id=%s
           ORDER BY d.version DESC, g.created_at DESC LIMIT 1""",
        (story_id,),
    ).fetchone()
    if not row:
        raise LookupError(f"no approved draft/image for story {story_id}")
    if row["status"] not in ("approved", "image_generated", "awaiting_approval"):
        raise PublishError(f"story status {row['status']} is not publishable")

    if not settings.publish_enabled:
        conn.execute(
            "UPDATE stories SET status='publishing_blocked' WHERE id=%s", (story_id,)
        )
        raise PublishError("publish_enabled is off; story set to publishing_blocked")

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

    token, ig = _require_creds(settings)
    image_url = row["public_url"]
    if not image_url:
        raise PublishError("no public image URL (upload step required before Meta publish)")

    caption = (row["headline"] or "")[:2200]
    # Two-step Graph API container publish. This only runs when creds exist.
    r = httpx.post(
        f"https://graph.facebook.com/v20.0/{ig}/media",
        data={"image_url": image_url, "caption": caption, "access_token": token},
        timeout=60.0,
    )
    if r.status_code >= 400:
        raise PublishError(f"meta container error {r.status_code}: {r.text[:300]}")
    container = r.json().get("id")
    if not container:
        raise PublishError(f"meta container missing id: {r.text[:300]}")
    r2 = httpx.post(
        f"https://graph.facebook.com/v20.0/{ig}/media_publish",
        data={"creation_id": container, "access_token": token},
        timeout=60.0,
    )
    if r2.status_code >= 400:
        raise PublishError(f"meta publish error {r2.status_code}: {r2.text[:300]}")
    media_id = r2.json().get("id")
    conn.execute(
        """INSERT INTO publications
               (story_id, draft_id, image_id, provider, media_id, status, published_at)
           VALUES (%s,%s,%s,'instagram',%s,'published',now())
           ON CONFLICT (draft_id) DO UPDATE
           SET media_id=EXCLUDED.media_id, status='published', published_at=now()""",
        (story_id, row["draft_id"], row["image_id"], media_id),
    )
    conn.execute("UPDATE stories SET status='published' WHERE id=%s", (story_id,))
    return {"story_id": str(story_id), "media_id": media_id}
