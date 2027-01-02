"""Deterministic publish gate. No LLM. Blocks invented numbers/names and bad language."""

from __future__ import annotations

import json
import re

_BENGALI_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

# Acronyms must stay in Latin script. These are common letter-by-letter Bengali
# transliterations that must never reach a card.
_ACRONYM_TRANSLITERATIONS: dict[str, tuple[str, ...]] = {
    "NHRC": ("এনএইচআরসি",),
    "CBI": ("সিবিআই",),
    "NIA": ("এনআইএ",),
    "FIR": ("এফআইআর",),
    "DNA": ("ডিএনএ",),
    "CCTV": ("সিসিটিভি",),
    "EVM": ("ইভিএম",),
    "PIL": ("পিআইএল",),
    "RTI": ("আরটিআই",),
    "UAPA": ("ইউএপিএ",),
    "NCRB": ("এনসিআরবি",),
    "NCW": ("এনসিডব্লিউ",),
    "BJP": ("বিজেপি",),
    "RSS": ("আরএসএস",),
    "VHP": ("ভিএইচপি",),
}

# Bengali spelling corrections for broken compounds models tend to produce.
_MISSPELLINGS = {
    "হনুমভজন": "হনুমান ভজন",
    "হনুমভক্ত": "হনুমান ভক্ত",
    "হনুমজয়ন্তী": "হনুমান জয়ন্তী",
    "হনুমচালিসা": "হনুমান চালিশা",
    "হনুমমন্ত্র": "হনুমান মন্ত্র",
}

_SQUASH_RE = re.compile(r"[\s.\-–—]+")


def _norm(s: str) -> str:
    return (s or "").translate(_BENGALI_DIGITS).lower()


def _squash(s: str) -> str:
    return _SQUASH_RE.sub("", s or "")


def _numbers(text: str) -> set[str]:
    # capture number tokens (including decimals/commas)
    return set(re.findall(r"\d+(?:[.,]\d+)?", _norm(text)))


def _latin_names(text: str) -> set[str]:
    # crude: capitalized latin words of length>=3, excluding common sentence starters
    stop = {"The", "A", "An", "In", "On", "At", "To", "For", "And", "But", "Or", "If", "As"}
    return {w for w in re.findall(r"\b[A-Z][a-z]{2,}\b", text or "") if w not in stop}


def _draft_text(draft: dict) -> str:
    body = draft.get("body_paragraphs") or []
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except Exception:
            body = [body]
    body_text = "\n".join(str(p) for p in body if str(p).strip())
    headline = str(draft.get("headline") or "").strip()
    dek = str(draft.get("dek") or "")
    return headline + "\n" + dek + "\n" + body_text


def lint_language(draft: dict, report: dict | None = None) -> list[str]:
    """Detect bad acronym transliterations, broken Bengali words, invented acronyms."""
    text = _draft_text(draft)
    squashed = _squash(text)
    reasons: set[str] = set()

    for acronym, forms in _ACRONYM_TRANSLITERATIONS.items():
        for form in forms:
            if _squash(form) in squashed:
                reasons.add(f"bad_transliteration:{form}→{acronym}")

    # Any word starting with হনুম must be হনুমান — catches হনুমভজন-style dropouts.
    for match in re.finditer(r"হনুম(?!ান)[^\s।,!?;:'\"()]*", text):
        bad = match.group(0)
        good = _MISSPELLINGS.get(bad) or bad.replace("হনুম", "হনুমান", 1)
        reasons.add(f"bad_spelling:{bad}→{good}")

    if report:
        report_blob = json.dumps(report, ensure_ascii=False)
        known = {t.upper() for t in re.findall(r"[A-Za-z]{2,}", report_blob)}
        for token in sorted(set(re.findall(r"\b[A-Z]{2,}\b", text))):
            if token not in known:
                reasons.add(f"unverified_acronym:{token}")

    return sorted(reasons)


def evaluate_gate(draft: dict, report: dict) -> dict:
    headline = str(draft.get("headline") or "").strip()
    body = draft.get("body_paragraphs") or []
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except Exception:
            body = [body]
    body_text = "\n".join(str(p) for p in body if str(p).strip())
    text = _draft_text(draft)

    reasons: list[str] = []
    if not headline:
        reasons.append("missing_headline")
    if len(body_text) < 300:
        reasons.append("body_too_short")
    confirmed = report.get("confirmed_facts") or []
    official = report.get("official_statements") or []
    if not confirmed and not official:
        reasons.append("no_confirmed_basis")

    report_text = _norm(
        json.dumps(confirmed, ensure_ascii=False)
        + " "
        + json.dumps(official, ensure_ascii=False)
        + " "
        + str(report.get("summary_english") or "")
    )
    draft_nums = _numbers(text)
    report_nums = _numbers(report_text)
    bad_nums = sorted(n for n in draft_nums if n not in report_nums)
    # allow small/common numbers that appear as formatting
    bad_nums = [n for n in bad_nums if n not in {"1", "2", "3", "4", "5"}]
    if bad_nums:
        reasons.append("unverified_numbers:" + ",".join(bad_nums[:8]))

    draft_names = _latin_names(text)
    report_names = _latin_names(json.dumps(report, ensure_ascii=False))
    bad_names = sorted(n for n in draft_names if n not in report_names)
    if bad_names:
        reasons.append("unverified_names:" + ",".join(bad_names[:8]))

    reasons.extend(lint_language(draft, report))
    return {"ok": len(reasons) == 0, "reasons": reasons}
