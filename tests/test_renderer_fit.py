"""Card template contract: logo, fonts, source line, and browser auto-fit."""

from __future__ import annotations

from newsroom.renderer import _html, card_paragraphs, source_label

SHORT = ("সংক্ষিপ্ত শিরোনাম", "একটি ছোট ডেক।", ["একটি অনুচ্ছেদ।", "আরেকটি অনুচ্ছেদ।"])


def test_card_paragraphs_prefers_body_and_tops_up_with_dek():
    body = ["এক", "দুই", "তিন", "চার"]
    assert card_paragraphs("ডেক", body) == body
    assert card_paragraphs("ডেক", ["এক", "দুই"]) == ["ডেক", "এক", "দুই"]
    assert card_paragraphs("", []) == []


def test_card_html_carries_logo_fonts_brand_and_hides_overflow():
    html = _html(*SHORT, "https://opindia.com/story")
    assert 'class="logo"' in html
    assert "data:image/png;base64," in html
    assert "@font-face" in html
    assert "HINDU WATCH" in html
    assert "overflow:hidden" in html
    assert "NEWSROOM" not in html


def test_card_html_has_browser_autofit_script_and_template_layout():
    html = _html(*SHORT, "https://opindia.com/story")
    assert "document.fonts" in html
    assert 'id="headline"' in html
    assert 'id="body"' in html
    assert "text-align:center" in html
    assert "linear-gradient" not in html
    assert "eyebrow" not in html


def test_card_html_source_line_matches_template():
    html = _html(*SHORT, "https://opindia.com/story")
    assert "Source: OpIndia | https://opindia.com/story" in html
    html2 = _html(*SHORT, "https://example.org/a")
    assert "Source: Example | https://example.org/a" in html2


def test_source_label_handles_bare_names():
    assert source_label("OpIndia") == "Source: OpIndia"
    assert source_label("") == "Source"


def test_empty_body_is_handled():
    html = _html("শিরোনাম", "", [], "https://opindia.com/x")
    assert "<h1" in html
    assert "<p>" not in html
    assert "Source: OpIndia" in html


def test_html_escapes_content():
    html = _html("<b>শিরোনাম</b>", "", ["a & b"], "https://opindia.com/<x>")
    assert "&lt;b&gt;" in html
    assert "a &amp; b" in html
    assert "&lt;x&gt;" in html
