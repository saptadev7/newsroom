"""Normalisation and similarity used for de-duplication.

Two different jobs live here, and conflating them is the classic way a newsroom
publishes the same story twice or merges two different ones:

1. **Identity** - `canonical_url` and `fingerprint`. Exact, cheap, safe to act
   on by itself. Same canonical URL means same article.
2. **Candidacy** - `lexical_similarity`. A score that says "these two headlines
   are worth comparing", *not* "these are the same story".

Lexical scores overlap badly on short headlines. Measured on real pairs:

    0.79  "Three killed in blast at Howrah station" / "...Howrah railway station"   (same)
    0.66  "Bengal assembly passes new bill on land rights" / "...land rights bill"   (same)
    0.54  "Cabinet approves the new budget" / "Cabinet rejects the new budget"      (opposite)

Any threshold that catches the real duplicates also catches the antonym, so the
pipeline never merges on this score alone: candidates go to an adjudicator
(embedding cosine, then an explicit model check) before `merged_into` is set.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# Query parameters that never distinguish one article from another.
TRACKING_PARAMS = frozenset(
    {
        "fbclid", "gclid", "dclid", "msclkid", "yclid", "igshid",
        "mc_cid", "mc_eid", "ref", "ref_src", "referrer", "source", "src",
        "_ga", "output", "share", "s",
    }
)
TRACKING_PREFIXES = ("utm_", "pk_", "mtm_", "hsa_", "vero_", "at_")

# AMP and print variants of the same article.
URL_NOISE_SUFFIXES = ("/amp", "/amp/", "/print", "/print/", ".amp", ".amp.html", "/amp.html")

_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)

BENGALI_STOPWORDS = frozenset(
    {
        "এবং", "বা", "কিন্তু", "তার", "তিনি", "এই", "সেই", "একটি", "একটা", "হয়",
        "হয়েছে", "হয়েছেন", "করে", "করেছে", "থেকে", "জন্য", "সাথে", "মধ্যে", "আর",
        "ও", "না", "নেই", "আছে", "ছিল", "হবে", "বলে", "যে", "কে", "কি", "পর",
    }
)
ENGLISH_STOPWORDS = frozenset(
    {
        "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "for", "with",
        "at", "by", "from", "as", "is", "are", "was", "were", "be", "been", "has",
        "have", "had", "that", "this", "it", "its", "says", "said",
    }
)
STOPWORDS = BENGALI_STOPWORDS | ENGLISH_STOPWORDS

# A prefilter, deliberately generous: it decides what to *look at*, and the
# adjudicator decides what to merge.
CANDIDATE_THRESHOLD = 0.55


def canonical_url(raw: str) -> str:
    """Reduce a URL to the form used as a story's identity."""
    raw = (raw or "").strip()
    if not raw:
        return ""

    parts = urlsplit(raw)
    scheme = (parts.scheme or "https").lower()
    if scheme not in {"http", "https"}:
        return raw  # mailto:, tel:, javascript: - not ours to normalise

    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    port = parts.port
    netloc = host
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{host}:{port}"
    if parts.username:
        netloc = host  # credentials are never part of an article's identity

    path = re.sub(r"/{2,}", "/", parts.path or "/")
    lowered = path.lower()
    for suffix in URL_NOISE_SUFFIXES:
        if lowered.endswith(suffix):
            path = path[: -len(suffix)] or "/"
            break
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")

    kept = []
    for key, value in parse_qsl(parts.query, keep_blank_values=False):
        low = key.lower()
        if low in TRACKING_PARAMS or low.startswith(TRACKING_PREFIXES):
            continue
        kept.append((key, value))
    kept.sort()

    return urlunsplit((scheme, netloc, path, urlencode(kept), ""))


def normalize_title(title: str) -> str:
    """Lower-case, NFC-normalise and strip punctuation from a headline."""
    text = unicodedata.normalize("NFC", title or "").lower()
    text = re.sub(r"[\u2018\u2019\u201c\u201d\u2013\u2014]", " ", text)
    text = re.sub(r"[^\w\s\u0980-\u09FF]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def tokens(text: str, *, drop_stopwords: bool = True) -> list[str]:
    """Word tokens, optionally without stopwords. Script-agnostic."""
    words = _WORD_RE.findall(unicodedata.normalize("NFC", text or "").lower())
    if drop_stopwords:
        return [w for w in words if w not in STOPWORDS]
    return words


def char_ngrams(text: str, n: int = 4) -> set[str]:
    """Character n-grams over the normalised headline.

    Character grams survive Bengali inflection better than word grams
    (যাচ্ছেন / যাচ্ছেন, দিল্লি / দিল্লিতে) and tolerate word order changes.
    """
    squashed = normalize_title(text).replace(" ", "_")
    if len(squashed) <= n:
        return {squashed} if squashed else set()
    return {squashed[i : i + n] for i in range(len(squashed) - n + 1)}


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def lexical_similarity(a: str, b: str) -> float:
    """Blend of word and character overlap, in [0, 1].

    A candidate score, not a verdict - see the module docstring.
    """
    if not a or not b:
        return 0.0
    if normalize_title(a) == normalize_title(b):
        return 1.0
    return 0.5 * _jaccard(set(tokens(a)), set(tokens(b))) + 0.5 * _jaccard(
        char_ngrams(a), char_ngrams(b)
    )


def is_duplicate_candidate(a: str, b: str, *, threshold: float = CANDIDATE_THRESHOLD) -> bool:
    """Cheap prefilter for the duplicate-detection stage.

    True means "send both headlines to the adjudicator", never "merge them".
    """
    return lexical_similarity(a, b) >= threshold


def digest(value: str) -> str:
    """Stable 32-hex-character digest, used for indexed uniqueness columns."""
    return hashlib.blake2b(value.encode("utf-8"), digest_size=16).hexdigest()


def fingerprint(*, canonical: str, title: str) -> str:
    """The single value stored on a story row for exact-duplicate lookups."""
    return digest(f"{canonical}\x00{normalize_title(title)}")
