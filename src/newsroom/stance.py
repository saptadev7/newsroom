"""Relevance scoring for the Hindu watcher filter.

Pure, deterministic, quota-free. Runs on every discovered story before any
LLM call so the expensive stages only see stories that matter to the frame.

Scoring:
  strong keywords (weight 5 each): ram mandir, ayodhya, cow protection, love
    jihad, ghar wapsi, religious conversion, demographic change, hindutva
  medium keywords (weight 2 each): hindu, temple, mandir, diwali, holi,
    navratri, kumbh mela, sanskrit, vedic, brahmin, sadhvi, kar seva,
    pilgrimage, vhp, rss, anti-hindu, hinduphobia, communal tension, beef,
    mosque dispute

score = min(1.0, total_weight / 8)
Hard requirement: at least one strong keyword must match.
Threshold: 0.6  (one strong keyword alone = 5/8 = 0.625 passes)

All matching is case-insensitive, NFC-normalised, script-agnostic (English
and Bengali keywords both work).
"""

from __future__ import annotations

import unicodedata

STRONG_KEYWORDS: dict[str, int] = {
    # English — core Hindu-watch signals
    "ram mandir": 5,
    "ayodhya": 5,
    "cow protection": 5,
    "gau raksha": 5,
    "cow slaughter": 5,
    "beef ban": 5,
    "love jihad": 5,
    "land jihad": 5,
    "ghar wapsi": 5,
    "religious conversion": 5,
    "forced conversion": 5,
    "forcible conversion": 5,
    "demographic change": 5,
    "hindutva": 5,
    "hindus": 5,
    "hanuman": 5,
    "anti-hindu": 5,
    "hinduphobia": 5,
    # Hindu places of worship: an Indian "temple" is a Hindu temple.
    "temple": 5,
    "hindu temple": 5,
    "temple desecration": 5,
    "temple attack": 5,
    "temple vandal": 5,
    "idol desecration": 5,
    "murti desecration": 5,
    "ram temple": 5,
    "kashi vishwanath": 5,
    "krishna janmabhoomi": 5,
    "tirupati": 5,
    "sabarimala": 5,
    "jagannath": 5,
    # Hindus as people (violence, persecution, minorities)
    "hindu community": 5,
    "hindu minorities": 5,
    "hindu minority": 5,
    "hindu devotees": 5,
    "hindu family": 5,
    "hindu girl": 5,
    "hindu woman": 5,
    "hindu man": 5,
    "hindu killed": 5,
    "hindu murdered": 5,
    "kashmiri pandit": 5,
    "kashmiri hindu": 5,
    "bangladesh hindu": 5,
    "cow vigilante": 5,
    "cow smuggling": 5,
    "vote bank": 5,
    "appeasement politics": 5,
    # Hindu festivals
    "durga puja": 5,
    "ram navami": 5,
    "janmashtami": 5,
    "ganesh chaturthi": 5,
    "mahashivratri": 5,
    # Bengali
    "রামমন্দির": 5,
    "আযোধ্যা": 5,
    "গোহত্যা": 5,
    "গরুরক্ষা": 5,
    "ধর্মান্তর": 5,
    "ধর্মান্তরিত": 5,
    "গৃহwapasi": 5,
    "প্রেম জihad": 5,
    "সংখ্যালঘু": 5,
    "হিন্দুত্ব": 5,
    "মন্দির": 5,
    "মন্দিরে": 5,
    "হানুমান": 5,
    "মন্দির আক্রমণ": 5,
    "মন্দির ভাঙচুর": 5,
    "হিন্দু": 5,
    "হিন্দুরা": 5,
    "হিন্দু পরিবার": 5,
    "হিন্দু তরুণী": 5,
    "সনাতন": 5,
    "সনাতন ধর্ম": 5,
    "পুজো": 5,
    "দুর্গাপুজো": 5,
    "কালীপুজো": 5,
    "সরস্বতীপুজো": 5,
}

MEDIUM_KEYWORDS: dict[str, int] = {
    # English
    "hindu": 2,
    "mandir": 2,
    "diwali": 2,
    "holi": 2,
    "navratri": 2,
    "kumbh mela": 2,
    "sanskrit": 2,
    "vedic": 2,
    "brahmin": 2,
    "sadhvi": 2,
    "sadhu": 2,
    "sanyasi": 2,
    "shankaracharya": 2,
    "kar seva": 2,
    "pilgrimage": 2,
    "vhp": 2,
    "rss": 2,
    "communal tension": 2,
    "communal riot": 2,
    "communal violence": 2,
    "beef": 2,
    "mosque dispute": 2,
    "cow": 2,
    "mob": 2,
    "lynching": 2,
    "devotee": 2,
    "devotees": 2,
    "idol": 2,
    "murti": 2,
    "puja": 2,
    "pooja": 2,
    "bhajan": 2,
    "kirtan": 2,
    "priest": 2,
    "christian": 2,
    "church": 2,
    "missionary": 2,
    "conversion": 2,
    "minority": 2,
    "minorities": 2,
    "jihad": 2,
    "kashi": 2,
    "varanasi": 2,
    # Bengali
    "হিন্দু": 2,
    "সনাতন": 2,
    "ভগবান": 2,
    "দিওয়ালি": 2,
    "হোলী": 2,
    "নবরাত্রি": 2,
    "কুম্ভ মেলা": 2,
    "সতী": 2,
    "শাস্ত্র": 2,
    "গো-হত্যা": 2,
    "গোরু": 2,
    "মূর্তি": 2,
    "পুরোহিত": 2,
    "ভক্ত": 2,
    "কীর্তন": 2,
    "ভজন": 2,
    "ঢাক": 2,
    "ধর্ম": 2,
}

MAX_WEIGHT = 8.0
THRESHOLD = 0.6
MAX_MATCHES = 20


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text or "").lower()


def _count_keyword(text: str, keyword: str) -> int:
    return text.count(keyword)


def score_relevance(text: str) -> tuple[float, list[str]]:
    """Return (score, matched_keywords) for a story's text.

    score is in [0, 1]. matched_keywords lists each keyword found at least once.
    A strong keyword match is required for any non-zero result.
    """
    t = _norm(text)
    matches: list[str] = []
    total = 0

    seen_strong = set()
    for kw in STRONG_KEYWORDS:
        if kw in t:
            seen_strong.add(kw)
            matches.append(kw)
            total += STRONG_KEYWORDS[kw]

    seen_medium = set()
    for kw in MEDIUM_KEYWORDS:
        if kw in t:
            seen_medium.add(kw)
            matches.append(kw)
            total += MEDIUM_KEYWORDS[kw]

    score = min(1.0, total / MAX_WEIGHT)

    # Hard requirement: at least one strong keyword must be present.
    if not seen_strong:
        return 0.0, []

    return score, matches[:MAX_MATCHES]


def passes_filter(score: float) -> bool:
    return score >= THRESHOLD


def story_relevance(conn, story_id) -> float:
    """The story's Hindu-watcher relevance, scored on the spot when unset.

    Every pipeline stage calls this before spending anything: a story that is
    not about Hindus must never reach the researcher, the writer, the card, or
    the channel. Old rows predate the filter, so a NULL score is computed from
    the headline rather than trusted.
    """
    row = conn.execute(
        "SELECT title, relevance_score FROM stories WHERE id = %s", (story_id,)
    ).fetchone()
    if not row:
        return 0.0
    score = row["relevance_score"]
    if score is None:
        score, _ = score_relevance(row["title"] or "")
    return float(score)


def archive_if_irrelevant(conn, story_id) -> float | None:
    """Archive an off-topic story and return its score, or None when it passes."""
    score = story_relevance(conn, story_id)
    if passes_filter(score):
        return None
    conn.execute(
        """UPDATE stories
              SET status = 'archived',
                  relevance_score = %s
            WHERE id = %s AND status <> 'published'""",
        (score, story_id),
    )
    return score


def format_matches(matches: list[str]) -> str:
    return ", ".join(matches)


def score_story(title: str, summary: str | None = None) -> tuple[float, list[str]]:
    """Score a story from its title and optional summary."""
    parts = [title or "", summary or ""]
    combined = "\n".join(parts)
    return score_relevance(combined)
