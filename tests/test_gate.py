from newsroom.gate import evaluate_gate, lint_language


def _report(extra: str = "") -> dict:
    return {"confirmed_facts": ["একটি দুর্ঘটনা ঘটেছে" + extra], "official_statements": []}


def _draft(text: str, headline: str = "শিরোনাম", extra_body: str = "") -> dict:
    return {
        "headline": headline,
        "dek": "ডেক",
        "body_paragraphs": [text + " বিস্তারিত" * 60 + extra_body],
    }


def test_gate_blocks_unverified_number():
    draft = {"headline": "test", "dek": "x", "body_paragraphs": ["এই ঘটনায় ৬৫ জন মারা গেছে বলে জানা গেছে।" + " padded" * 40]}
    report = {"confirmed_facts": ["একটি দুর্ঘটনা ঘটেছে"], "official_statements": []}
    g = evaluate_gate(draft, report)
    assert not g["ok"]
    assert any("unverified_numbers" in r for r in g["reasons"])


def test_gate_passes_when_numbers_match():
    draft = {"headline": "test", "dek": "x", "body_paragraphs": ["প্রকল্পের খরচ ১০৬৮৫১ কোটি টাকা।" + " বিস্তারিত" * 40]}
    report = {"confirmed_facts": ["খরচ 106851 কোটি টাকা"], "official_statements": []}
    g = evaluate_gate(draft, report)
    assert g["ok"], g["reasons"]


def test_gate_blocks_broken_hanuman_spelling():
    g = evaluate_gate(_draft("হনুমভজন গাওয়ায় পুলিশকর্মী সাসপেন্ড।"), _report())
    assert not g["ok"]
    assert "bad_spelling:হনুমভজন→হনুমান ভজন" in g["reasons"]


def test_gate_accepts_correct_hanuman_spelling():
    g = evaluate_gate(_draft("হনুমান ভজন গাওয়ায় পুলিশকর্মী সাসপেন্ড।"), _report())
    assert g["ok"], g["reasons"]


def test_gate_blocks_bengali_acronym_transliteration():
    g = evaluate_gate(_draft("এনএইচআরসি নোটিশ দিয়েছে।"), _report())
    assert not g["ok"]
    assert "bad_transliteration:এনএইচআরসি→NHRC" in g["reasons"]


def test_gate_accepts_latin_acronym_present_in_report():
    report = _report()
    report["confirmed_facts"].append("NHRC issued notice")
    g = evaluate_gate(_draft("জাতীয় মানবাধিকার কমিশন (NHRC) নোটিশ দিয়েছে।"), report)
    assert g["ok"], g["reasons"]


def test_gate_accepts_bengali_expansion_without_transliterated_acronym():
    g = evaluate_gate(_draft("জাতীয় মানবাধিকার কমিশন নোটিশ দিয়েছে।"), _report())
    assert g["ok"], g["reasons"]


def test_gate_blocks_unverified_latin_acronym():
    g = evaluate_gate(_draft("এই ঘটনায় XYZ নোটিশ দিয়েছে।"), _report())
    assert not g["ok"]
    assert "unverified_acronym:XYZ" in g["reasons"]


def test_lint_language_flags_multiple_defects():
    reasons = lint_language({"headline": "হনুমভজন বনাম এনএইচআরসি", "body_paragraphs": []})
    assert "bad_spelling:হনুমভজন→হনুমান ভজন" in reasons
    assert "bad_transliteration:এনএইচআরসি→NHRC" in reasons
