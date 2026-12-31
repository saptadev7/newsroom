"""Deterministic publish gate. No LLM. Blocks invented numbers/names."""

from __future__ import annotations

import json
import re

_BENGALI_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def _norm(s: str) -> str:
    return (s or "").translate(_BENGALI_DIGITS).lower()


def _numbers(text: str) -> set[str]:
    # capture number tokens (including decimals/commas)
    return set(re.findall(r"\d+(?:[.,]\d+)?", _norm(text)))


def _latin_names(text: str) -> set[str]:
    # crude: capitalized latin words of length>=3, excluding common sentence starters
    stop = {"The", "A", "An", "In", "On", "At", "To", "For", "And", "But", "Or", "If", "As"}
    return {w for w in re.findall(r"\b[A-Z][a-z]{2,}\b", text or "") if w not in stop}


def evaluate_gate(draft: dict, report: dict) -> dict:
    headline = str(draft.get("headline") or "").strip()
    body = draft.get("body_paragraphs") or []
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except Exception:
            body = [body]
    body_text = "\n".join(str(p) for p in body if str(p).strip())
    text = headline + "\n" + str(draft.get("dek") or "") + "\n" + body_text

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

    return {"ok": len(reasons) == 0, "reasons": reasons}
