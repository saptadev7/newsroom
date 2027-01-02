"""Duplicate intelligence: clustering and the pre-review self-check."""

from __future__ import annotations

from newsroom.discovery import find_cluster_leader
from newsroom.writing import unsupported_details


def test_find_cluster_leader_matches_same_event():
    candidates = [
        {"id": "a", "title": "Hanuman bhajan row: NHRC notice to Mysuru police"},
        {"id": "b", "title": "Gujarat temple desecrated in Dang, shivling thrown"},
    ]
    leader = find_cluster_leader(
        candidates,
        "Hanuman bhajan row: NHRC issues notice to Mysuru Police over suspension",
    )
    assert leader is not None
    assert leader["id"] == "a"


def test_find_cluster_leader_ignores_different_event():
    candidates = [
        {"id": "a", "title": "Hanuman bhajan row: NHRC notice to Mysuru police"},
    ]
    leader = find_cluster_leader(
        candidates, "Gujarat trust wins national award for water conservation"
    )
    assert leader is None


def test_find_cluster_leader_empty_candidates():
    assert find_cluster_leader([], "anything at all") is None


def test_unsupported_details_flags_invented_number_and_acronym():
    allowed = "The constable was suspended on 29 December. NHRC issued a notice."
    issues = unsupported_details(
        "He was suspended after 15 years. The CBI must act, NHRC said.", allowed
    )
    assert any("15" in i for i in issues)
    assert any("CBI" in i for i in issues)
    assert not any("NHRC" in i for i in issues)


def test_unsupported_details_allows_stated_values():
    allowed = "NHRC issued a notice on 29 December 2026 to the Mysuru police."
    text = "NHRC issued a notice on 29 December 2026."
    assert unsupported_details(text, allowed) == []
