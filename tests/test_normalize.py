from __future__ import annotations

import pytest

from newsroom.normalize import (
    CANDIDATE_THRESHOLD,
    canonical_url,
    char_ngrams,
    digest,
    fingerprint,
    is_duplicate_candidate,
    lexical_similarity,
    normalize_title,
    tokens,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://www.Example.com/a/b/?utm_source=x&b=2&a=1#frag", "https://example.com/a/b?a=1&b=2"),
        ("http://example.com:80/x", "http://example.com/x"),
        ("https://example.com:443/x/", "https://example.com/x"),
        ("https://example.com/news/story/amp/", "https://example.com/news/story"),
        ("https://example.com/news/story.amp", "https://example.com/news/story"),
        ("https://example.com/?fbclid=abc", "https://example.com/"),
        ("https://example.com", "https://example.com/"),
        ("mailto:a@b.c", "mailto:a@b.c"),
        ("", ""),
    ],
)
def test_canonical_url(raw, expected):
    assert canonical_url(raw) == expected


def test_canonical_url_is_idempotent():
    once = canonical_url("https://www.thehindu.com/news/x/?utm_medium=social")
    assert canonical_url(once) == once


def test_canonical_url_drops_credentials():
    assert canonical_url("https://user:pw@example.com/a") == "https://example.com/a"


def test_normalize_title_strips_punctuation_and_case():
    messy = "WB Polls:  \u201cBig\u201d Win \u2014 Says TMC!"
    assert normalize_title(messy) == "wb polls big win says tmc"
    assert normalize_title("বাংলায়   নতুন  সরকার") == "বাংলায় নতুন সরকার"


def test_tokens_drop_stopwords_in_both_scripts():
    assert "the" not in tokens("The chief minister said this")
    assert "হয়েছে" not in tokens("মুখ্যমন্ত্রী বলেছেন যে এটি হয়েছে")


def test_char_ngrams_are_stable_and_short():
    grams = char_ngrams("Howrah station")
    assert all(len(g) == 4 for g in grams)
    assert char_ngrams("") == set()


@pytest.mark.parametrize(
    ("a", "b"),
    [
        (
            "Three killed in blast at Howrah station",
            "Three killed in blast at Howrah railway station",
        ),
        ("মুখ্যমন্ত্রী আজ দিল্লি যাচ্ছেন", "মুখ্যমন্ত্রী আজকে দিল্লি যাচ্ছেন"),
        (
            "Bengal assembly passes new bill on land rights",
            "West Bengal assembly passes land rights bill",
        ),
    ],
)
def test_real_duplicates_are_candidates(a, b):
    assert is_duplicate_candidate(a, b)


def test_unrelated_headlines_are_not_candidates():
    assert not is_duplicate_candidate(
        "Three killed in blast at Howrah station",
        "Budget session begins in parliament next week",
    )
    assert not is_duplicate_candidate(
        "মুখ্যমন্ত্রী আজ দিল্লি যাচ্ছেন",
        "বিরোধী দল আজ দিল্লিতে বিক্ষোভ করছে",
    )


def test_antonym_headlines_are_also_candidates():
    """Documents the limit we designed around, so nobody "fixes" it by raising
    the threshold and silently losing real duplicates.

    "approves" vs "rejects" scores high lexically, which is precisely why this
    score only nominates candidates and an adjudicator makes the decision.
    """
    antonym = lexical_similarity(
        "Cabinet approves the new budget",
        "Cabinet rejects the new budget",
    )
    unrelated = lexical_similarity(
        "Cabinet approves the new budget", "Budget session begins in parliament"
    )
    real_duplicate = lexical_similarity(
        "Three killed in blast at Howrah station",
        "Three killed in blast at Howrah railway station",
    )

    # It is nowhere near "unrelated"...
    assert antonym > 0.5
    # ...and sits within a hair of the candidate threshold, which is the point:
    assert antonym >= CANDIDATE_THRESHOLD - 0.02
    # ...but real duplicates still rank above it, so ordering carries signal
    # even though no fixed threshold does.
    assert antonym < real_duplicate
    assert unrelated < CANDIDATE_THRESHOLD


def test_lexical_similarity_is_symmetric_and_bounded():
    a = "Three killed in blast at Howrah station"
    b = "Budget session begins in parliament"
    assert lexical_similarity(a, b) == lexical_similarity(b, a)
    assert lexical_similarity(a, a) == 1.0
    assert lexical_similarity(a, "") == 0.0
    assert 0.0 <= lexical_similarity(a, b) <= 1.0


def test_digest_is_stable_and_short():
    assert digest("abc") == digest("abc")
    assert digest("abc") != digest("abd")
    assert len(digest("abc")) == 32


def test_fingerprint_ignores_punctuation_but_not_words():
    same = fingerprint(canonical="https://a.com/1", title="Hello!")
    assert same == fingerprint(canonical="https://a.com/1", title="hello")
    assert same != fingerprint(canonical="https://a.com/2", title="Hello!")
    assert same != fingerprint(canonical="https://a.com/1", title="Hello world")
