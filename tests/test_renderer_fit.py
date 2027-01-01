"""The card must never spill past 1350px, whatever the writer produced."""

from __future__ import annotations

from newsroom.renderer import TIERS, H, _est_height, _html, fit_body

SHORT = ("সংক্ষিপ্ত শিরোনাম", "একটি ছোট ডেক।", ["একটি অনুচ্ছেদ।", "আরেকটি অনুচ্ছেদ।"])
LONG_HEADLINE = "আহওয়ার ড্যাং জেলায় হনুমান মন্দিরে চরম অপমান, আর পুলিশ বলছে সবটাই মানসিক বিকার" * 2
LONG_PARA = "পুলিশের উপ-সুপারিনটেনডেন্ট জানান, তদন্তে দেখা গেছে মূর্তিটি একটি মানসিকভাবে অসুস্থ ব্যক্তি ভেঙেছে। " * 6


def test_short_card_keeps_every_paragraph_and_the_biggest_type():
    tier, paras, truncated = fit_body(*SHORT)
    assert tier == TIERS[0]
    assert len(paras) == 2
    assert truncated is False


def test_long_card_fits_inside_the_frame():
    body = [LONG_PARA] * 4
    tier, paras, _ = fit_body(LONG_HEADLINE, LONG_PARA[:120], body)
    assert _est_height(LONG_HEADLINE, LONG_PARA[:120], paras, tier) <= H


def test_long_card_drops_paragraphs_rather_than_overflowing():
    body = [LONG_PARA] * 4
    _, paras, truncated = fit_body(LONG_HEADLINE, LONG_PARA[:120], body)
    assert len(paras) < 4 or truncated


def test_absurd_input_still_fits():
    headline = "শিরোনাম " * 60
    body = [LONG_PARA * 3]
    tier, paras, truncated = fit_body(headline, LONG_PARA, body)
    assert _est_height(headline, LONG_PARA, paras, tier) <= H
    assert truncated is True


def test_card_html_carries_the_brand_and_hides_overflow():
    html = _html(*SHORT, "Test Source")
    assert "HINDU WATCH" in html
    assert "overflow:hidden" in html
    assert "NEWSROOM" not in html


def test_empty_body_is_handled():
    tier, paras, _ = fit_body("শিরোনাম", "", [])
    assert paras == []
    assert tier == TIERS[0]
