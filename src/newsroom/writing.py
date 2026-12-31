"""Bengali writing + editorial review for a verified story."""

from __future__ import annotations

import json

from .config import Settings
from .db import enqueue
from .llm import complete_json

WRITE_PROMPT = '''You are a senior Bengali newsroom editor. Write a straight news post in Bengali.

CRITICAL: You may use ONLY the "Confirmed facts" and "Official statements" below.
Do NOT use Reported claims, Allegations, Unverified, Timeline, or the Summary except to understand context.
Do NOT add any number, name, date, quote, cause, or detail that is not written in Confirmed facts / Official statements.
If a detail is missing, omit it. Short but fully supported is better than complete but invented.

<report>
Title: {title}
Source: {url}
Confirmed facts (ONLY allowed basis): {confirmed}
Official statements (ONLY allowed basis): {official}
DO NOT USE (for context only, forbidden in draft): claims={claims} allegations={allegations} unverified={unverified}
</report>

Reply with JSON only:
{{
  "headline": "Bengali headline, max 90 chars",
  "dek": "1 Bengali sentence",
  "body_paragraphs": ["para 1", "para 2", "para 3"],
  "sources": ["source name or url"],
  "kind": "straight"
}}
Rules: 3-4 short paragraphs. Every sentence must be traceable to Confirmed facts or Official statements. Bengali text only. No markdown.'''

REVIEW_PROMPT = '''You are the editorial reviewer. Check this Bengali draft against the verified report.

<report>
Confirmed facts: {confirmed}
Unverified: {unverified}
Allegations: {allegations}
</report>

<draft>
Headline: {headline}
Dek: {dek}
Body: {body}
</draft>

Return JSON only:
{{
  "verdict": "approved|needs_revision|rejected",
  "feedback": ["short issue"],
  "checks": {{"factual": true, "neutral": true, "bengali": true, "no_invention": true}}
}}
Approve only if every claim in the draft is supported by the report or clearly marked as allegation/unverified.'''


def _j(v):
    return json.dumps(v, ensure_ascii=False)


def run_write(conn, settings: Settings, story_id) -> dict:
    row = conn.execute(
        """SELECT s.id, s.title, s.canonical_url, r.summary_english, r.confirmed_facts,
                  r.reported_claims, r.allegations, r.official_statements, r.unverified, r.timeline
           FROM stories s JOIN research_reports r ON r.story_id = s.id
           WHERE s.id = %s""",
        (story_id,),
    ).fetchone()
    if not row:
        raise LookupError(f"no verified report for story {story_id}")

    conn.execute("UPDATE stories SET status='writing_pending' WHERE id=%s", (story_id,))
    draft = complete_json(
        settings,
        "research",  # reuse writing-capable model slot; task routing can evolve later
        WRITE_PROMPT.format(
            title=row["title"],
            url=row["canonical_url"],
            summary=row["summary_english"] or "",
            confirmed=_j(row["confirmed_facts"]),
            claims=_j(row["reported_claims"]),
            allegations=_j(row["allegations"]),
            official=_j(row["official_statements"]),
            unverified=_j(row["unverified"]),
            timeline=_j(row["timeline"]),
        ),
        max_tokens=2200,
        story_id=str(story_id),
    )

    headline = str(draft.get("headline") or "").strip()[:200]
    dek = str(draft.get("dek") or "").strip()[:500]
    body = [str(p).strip() for p in (draft.get("body_paragraphs") or []) if str(p).strip()]
    if not headline or not body:
        raise RuntimeError("writer returned empty draft")

    version = conn.execute(
        "SELECT COALESCE(MAX(version),0)+1 AS v FROM content_drafts WHERE story_id=%s",
        (story_id,),
    ).fetchone()["v"]
    draft_id = conn.execute(
        """INSERT INTO content_drafts
           (story_id, version, kind, headline, dek, body_paragraphs, sources, char_count,
            provider, model, status)
           VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s,%s,'in_review')
           RETURNING id""",
        (
            story_id, version, str(draft.get("kind") or "straight"),
            headline, dek, json.dumps(body, ensure_ascii=False),
            json.dumps(draft.get("sources") or [row["canonical_url"]], ensure_ascii=False),
            sum(len(p) for p in body), "gemini", settings.model_writing,
        ),
    ).fetchone()["id"]

    conn.execute("UPDATE stories SET status='editorial_review' WHERE id=%s", (story_id,))
    enqueue(conn, "review", {"draft_id": str(draft_id), "story_id": str(story_id)},
            dedupe_key=f"review:{draft_id}")
    return {"story_id": str(story_id), "draft_id": str(draft_id), "version": version}


def run_review(conn, settings: Settings, draft_id) -> dict:
    row = conn.execute(
        """SELECT d.id, d.story_id, d.headline, d.dek, d.body_paragraphs,
                  r.summary_english, r.confirmed_facts, r.unverified, r.allegations,
                  r.official_statements
           FROM content_drafts d
           JOIN research_reports r ON r.story_id = d.story_id
           WHERE d.id = %s""",
        (draft_id,),
    ).fetchone()
    if not row:
        raise LookupError(f"no draft {draft_id}")

    review = complete_json(
        settings,
        "verify",
        REVIEW_PROMPT.format(
            confirmed=_j(row["confirmed_facts"]),
            unverified=_j(row["unverified"]),
            allegations=_j(row["allegations"]),
            headline=row["headline"],
            dek=row["dek"] or "",
            body=_j(row["body_paragraphs"]),
        ),
        max_tokens=900,
        story_id=str(row["story_id"]),
    )
    verdict = str(review.get("verdict") or "needs_revision")
    if verdict not in ("approved", "needs_revision", "rejected"):
        verdict = "needs_revision"

    # Mechanical gate is the real publish blocker (no human approval).
    from .gate import evaluate_gate
    gate = evaluate_gate(
        {"headline": row["headline"], "dek": row["dek"], "body_paragraphs": row["body_paragraphs"]},
        {
            "confirmed_facts": row["confirmed_facts"],
            "official_statements": row["official_statements"],
            "summary_english": row["summary_english"],
        },
    )
    final_verdict = "approved" if gate["ok"] else "needs_revision"
    feedback = list(review.get("feedback") or [])
    if not gate["ok"]:
        feedback = gate["reasons"] + feedback

    conn.execute(
        """INSERT INTO editorial_reviews (draft_id, verdict, feedback, checks, provider, model)
           VALUES (%s,%s,%s::jsonb,%s::jsonb,%s,%s)""",
        (
            draft_id, final_verdict,
            json.dumps(feedback, ensure_ascii=False),
            json.dumps({"gate": gate, "llm": review.get("checks") or {}}, ensure_ascii=False),
            "gate+groq", settings.model_second_opinion,
        ),
    )

    status_map = {
        "approved": ("approved", "approved"),  # machine-approved, no human gate
        "needs_revision": ("revision_required", "revision_required"),
        "rejected": ("rejected", "rejected"),
    }
    draft_status, story_status = status_map[final_verdict]
    conn.execute("UPDATE content_drafts SET status=%s WHERE id=%s", (draft_status, draft_id))
    conn.execute("UPDATE stories SET status=%s WHERE id=%s", (story_status, row["story_id"]))
    if final_verdict == "approved":
        enqueue(conn, "render", {"draft_id": str(draft_id), "story_id": str(row["story_id"])},
                dedupe_key=f"render:{draft_id}")
    if final_verdict == "needs_revision":
        v = conn.execute(
            "SELECT COUNT(*) AS n FROM content_drafts WHERE story_id=%s", (row["story_id"],)
        ).fetchone()["n"]
        if v < 3:
            enqueue(conn, "write", {"story_id": str(row["story_id"])},
                    dedupe_key=f"write:{row['story_id']}:v{v+1}")
    return {
        "draft_id": str(draft_id),
        "story_id": str(row["story_id"]),
        "verdict": final_verdict,
        "gate": gate,
    }
