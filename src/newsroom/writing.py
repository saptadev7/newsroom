"""Bengali writing + editorial review for a verified story."""

from __future__ import annotations

import json
import re

from .config import Settings
from .db import enqueue
from .llm import complete_json

WRITE_PROMPT = '''You are a Bengali columnist who writes like an assertive pro-Hindutva advocate — not a neutral news reporter. Write in first-person conviction. Lead with outrage or vindication, not with a dry summary. End on a jab or a challenge.

You may use ONLY the "Confirmed facts" and "Official statements" below. Do NOT add any number, name, date, quote, cause, or detail not written there. If a detail is missing, omit it.

Voice rules:
- Speak like a columnist with a point of view, not a wire-desk reporter.
- Bengali prose. Short punchy sentences.
- Start with the charge/claim, not " sources say".
- End with a pointed line — a challenge to the system, the media, or the government.
- No polite neutrality. No "both sides".

Language rules (mandatory, never break):
- Keep acronyms, abbreviations and official body names in Latin script exactly as in the report: NHRC, CBI, NIA, FIR, DNA, CCTV, EVM, PIL, etc. NEVER spell an acronym letter-by-letter in Bengali (no এনএইচআরসি, সিবিআই, ডিএনএ).
- First mention may expand the name in Bengali and keep the Latin acronym in parentheses: জাতীয় মানবাধিকার কমিশন (NHRC). After that write NHRC.
- Use standard Bengali orthography: never drop or merge letters. Always write হনুমান (হনুমান ভজন, হনুমান জয়ন্তী) — never হনুমভজন.
- Do not invent acronyms, names or abbreviations; use only what appears in the report.

<report>
Title: {title}
Source: {url}
Confirmed facts (ONLY allowed basis): {confirmed}
Official statements (ONLY allowed basis): {official}
DO NOT USE (for context only, forbidden in draft): claims={claims} allegations={allegations} unverified={unverified}
</report>{revision_block}

Reply with JSON only:
{{
  "headline": "Bengali headline, max 42 chars, assertive and punchy (fits two big lines on the card)",
  "dek": "1 short Bengali sentence, max 120 chars",
  "body_paragraphs": ["para 1", "para 2", "para 3", "para 4"],
  "sources": ["source name or url"],
  "kind": "opinion"
}}
Rules: 4 short paragraphs in Bengali, each 100-140 characters (2-3 lines on the card, never over 170). Every sentence traceable to Confirmed facts or Official statements. Advocate tone throughout. No markdown.'''

REVIEW_PROMPT = '''You are a senior Bengali columnist and Hindutva advocate reviewer. Check this draft against the verified report, and check its Bengali language quality.

<report>
Confirmed facts: {confirmed}
Official statements: {official}
Unverified: {unverified}
Allegations: {allegations}
</report>

<draft>
Headline: {headline}
Dek: {dek}
Body: {body}
</draft>

Language checks (all mandatory):
- orthography: standard Bengali spelling; reject broken words like হনুমভজন (must be হনুমান ভজন).
- acronyms: acronyms stay in Latin script (NHRC, CBI, NIA, FIR, DNA, CCTV...); reject letter-by-letter Bengali forms like এনএইচআরসি. Bengali expansions without the bad transliteration are fine.
- spelling: no typos or invented words.

Return JSON only:
{{
  "verdict": "approved|needs_revision|rejected",
  "feedback": ["short issue naming the exact offending word and its correction"],
  "checks": {{"factual": true, "neutral": false, "bengali": true, "no_invention": true, "orthography": true, "acronyms": true, "spelling": true}}
}}

Approve only if: every number/name/date/quote in the draft is traceable to Confirmed facts or Official statements, the draft keeps an assertive advocate tone, AND orthography, acronyms and spelling checks all pass. If any language check fails, verdict must be "needs_revision" and feedback must name the exact offending word and correction. Reject only if it invents facts. Do NOT reject for being partisan — that is the point.'''

_LANGUAGE_CHECKS = (
    "factual", "no_invention", "bengali", "orthography", "acronyms", "spelling",
)


def _j(v):
    return json.dumps(v, ensure_ascii=False)


def build_revision_block(previous: dict | None, feedback: list[str]) -> str:
    """Prompt addendum for a rewrite: previous draft plus the exact blocking issues."""
    if not previous:
        return ""
    items = [str(f).strip() for f in (feedback or []) if str(f).strip()]
    if not items:
        return ""
    payload = {
        "headline": previous.get("headline") or "",
        "dek": previous.get("dek") or "",
        "body_paragraphs": previous.get("body_paragraphs") or [],
    }
    bullets = "\n".join(f"- {item}" for item in items)
    return (
        "\n\n<previous_rejected_draft>\n"
        + _j(payload)
        + "\n</previous_rejected_draft>\n"
        + "<fix_these_issues>\n"
        + bullets
        + "\n</fix_these_issues>\n"
        + "The previous draft was rejected for the issues above. Rewrite from the confirmed facts "
        + "and fix every issue. Do not repeat rejected spellings, transliterations or invented details."
    )


_NUMBER_RE = re.compile(r"\b\d{1,4}(?:[.,]\d+)?\b")
_ACRONYM_RE = re.compile(r"\b[A-Z][A-Z0-9]{1,7}\b")


def unsupported_details(text: str, allowed: str) -> list[str]:
    """Numbers and Latin acronyms in the draft that the report never stated.

    A cheap, deterministic self-check that runs before the reviewer: it cannot
    judge a name against a role, but it reliably catches invented figures and
    made-up abbreviations, which are the most common fabrication.
    """
    allowed_low = (allowed or "").lower()
    issues: list[str] = []
    for number in sorted(set(_NUMBER_RE.findall(text or ""))):
        if number.lower() not in allowed_low:
            issues.append(f"number {number} is not in the confirmed facts")
    for acronym in sorted(set(_ACRONYM_RE.findall(text or ""))):
        if acronym.lower() not in allowed_low:
            issues.append(f"acronym {acronym} is not in the confirmed facts")
    return issues[:8]


def feedback_list(review: dict) -> list[str]:
    """Reviewer feedback as clean strings, accepting a string or a list."""
    raw = review.get("feedback") or []
    if isinstance(raw, str):
        raw = [raw]
    return [str(item).strip() for item in raw if str(item).strip()]


def failed_checks(review: dict) -> list[str]:
    checks = review.get("checks")
    if not isinstance(checks, dict):
        return list(_LANGUAGE_CHECKS)
    return [key for key in _LANGUAGE_CHECKS if checks.get(key) is not True]


def final_review_verdict(review: dict, gate: dict) -> str:
    """Approve only when both the deterministic gate and the reviewer pass."""
    verdict = str(review.get("verdict") or "needs_revision")
    if verdict not in ("approved", "needs_revision", "rejected"):
        verdict = "needs_revision"
    if verdict == "rejected":
        return "rejected"
    if not gate.get("ok") or verdict != "approved" or failed_checks(review):
        return "needs_revision"
    return "approved"


def run_write(conn, settings: Settings, story_id) -> dict:
    row = conn.execute(
        """SELECT s.id, s.title, s.canonical_url, r.summary_english, r.confirmed_facts,
                  r.reported_claims, r.allegations, r.official_statements, r.unverified, r.timeline
           FROM stories s JOIN research_reports r ON r.story_id = s.id
           WHERE s.id = %s""",
        (story_id,),
    ).fetchone()
    if not row:
        exists = conn.execute("SELECT 1 AS x FROM stories WHERE id=%s", (story_id,)).fetchone()
        if not exists:
            return {"skipped": "story no longer exists", "story_id": str(story_id)}
        raise LookupError(f"no verified report for story {story_id}")

    conn.execute("UPDATE stories SET status='writing_pending' WHERE id=%s", (story_id,))
    prev = conn.execute(
        """SELECT d.headline, d.dek, d.body_paragraphs, er.feedback
           FROM content_drafts d
           LEFT JOIN LATERAL (
               SELECT feedback FROM editorial_reviews
               WHERE draft_id = d.id ORDER BY created_at DESC LIMIT 1
           ) er ON true
           WHERE d.story_id = %s
           ORDER BY d.version DESC LIMIT 1""",
        (story_id,),
    ).fetchone()
    revision_block = ""
    if prev:
        feedback = prev["feedback"] or []
        if isinstance(feedback, str):
            feedback = [feedback]
        revision_block = build_revision_block(
            {
                "headline": prev["headline"],
                "dek": prev["dek"] or "",
                "body_paragraphs": prev["body_paragraphs"],
            },
            list(feedback),
        )
    meta: dict = {}

    def ask(extra_block: str) -> dict:
        return complete_json(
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
                revision_block=extra_block,
            ),
            max_tokens=2200,
            story_id=str(story_id),
            meta=meta,
        )

    draft = ask(revision_block)

    # Self-check before the reviewer sees it: every number and acronym must
    # exist in the allowed facts. One silent rewrite is cheaper than a full
    # review round-trip, and the reviewer still has the final say.
    allowed_text = _j(row["confirmed_facts"]) + " " + _j(row["official_statements"])
    first_text = " ".join(
        [
            str(draft.get("headline") or ""),
            str(draft.get("dek") or ""),
            " ".join(str(p) for p in (draft.get("body_paragraphs") or [])),
        ]
    )
    problems = unsupported_details(first_text, allowed_text)
    if problems:
        draft = ask(build_revision_block(draft, problems))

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
            sum(len(p) for p in body), meta.get("provider") or "unknown",
            meta.get("model") or settings.model_writing,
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
        return {"skipped": "draft no longer exists", "draft_id": str(draft_id)}

    review = complete_json(
        settings,
        "verify",
        REVIEW_PROMPT.format(
            confirmed=_j(row["confirmed_facts"]),
            official=_j(row["official_statements"]),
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
    final_verdict = final_review_verdict(review, gate)
    feedback = feedback_list(review)
    failed = failed_checks(review)
    if failed:
        feedback += [f"failed_check:{key}" for key in failed]
    if not gate["ok"]:
        feedback = gate["reasons"] + feedback
    if final_verdict == "needs_revision" and not feedback:
        feedback = ["draft did not pass review"]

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
