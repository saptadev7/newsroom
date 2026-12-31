from newsroom.gate import evaluate_gate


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
