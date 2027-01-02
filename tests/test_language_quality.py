from newsroom.publisher_telegram import run_publish
from newsroom.writing import (
    WRITE_PROMPT,
    build_revision_block,
    failed_checks,
    feedback_list,
    final_review_verdict,
)


class _Settings:
    publish_enabled = True


class _Cursor:
    def __init__(self, row):
        self._row = row

    def fetchone(self):
        return self._row


class _Conn:
    def __init__(self, row):
        self.row = row
        self.sql: list[str] = []

    def execute(self, sql, params=None):
        self.sql.append(sql)
        return _Cursor(self.row if "FROM stories s" in sql else None)

GOOD_CHECKS = {
    "factual": True,
    "no_invention": True,
    "bengali": True,
    "orthography": True,
    "acronyms": True,
    "spelling": True,
}


def test_write_prompt_forbids_transliterated_acronyms_and_broken_spelling():
    prompt = WRITE_PROMPT.lower()
    assert "nhrc" in prompt
    assert "এনএইচআরসি" in WRITE_PROMPT
    assert "হনুমভজন" in WRITE_PROMPT
    assert "হনুমান ভজন" in WRITE_PROMPT
    assert "latin script" in prompt
    assert "{revision_block}" in WRITE_PROMPT


def test_final_verdict_requires_gate_and_reviewer_approval():
    approved = {"verdict": "approved", "checks": GOOD_CHECKS}
    assert final_review_verdict(approved, {"ok": True}) == "approved"
    assert final_review_verdict(approved, {"ok": False}) == "needs_revision"
    assert final_review_verdict({"verdict": "needs_revision", "checks": GOOD_CHECKS}, {"ok": True}) == "needs_revision"


def test_final_verdict_blocks_failed_language_checks():
    review = {"verdict": "approved", "checks": {**GOOD_CHECKS, "acronyms": False}}
    assert final_review_verdict(review, {"ok": True}) == "needs_revision"


def test_final_verdict_blocks_missing_checks():
    review = {"verdict": "approved", "checks": {"factual": True}}
    assert final_review_verdict(review, {"ok": True}) == "needs_revision"


def test_failed_checks_lists_only_failed_language_keys():
    review = {"checks": {**GOOD_CHECKS, "spelling": False, "neutral": False}}
    assert failed_checks(review) == ["spelling"]


def test_feedback_list_accepts_string():
    assert feedback_list({"feedback": "হনুমভজন should be হনুমান ভজন"}) == [
        "হনুমভজন should be হনুমান ভজন"
    ]
    assert feedback_list({"feedback": ["one", " ", "two"]}) == ["one", "two"]
    assert feedback_list({}) == []


def test_revision_block_carries_previous_draft_and_exact_fix():
    block = build_revision_block(
        {"headline": "হনুমভজন বিতর্ক", "dek": "ডেক", "body_paragraphs": ["এনএইচআরসি নোটিশ"]},
        ["bad_spelling:হনুমভজন→হনুমান ভজন", "bad_transliteration:এনএইচআরসি→NHRC"],
    )
    assert "previous_rejected_draft" in block
    assert "fix_these_issues" in block
    assert "bad_spelling:হনুমভজন→হনুমান ভজন" in block
    assert "bad_transliteration:এনএইচআরসি→NHRC" in block
    assert "হনুমভজন" in block
    assert build_revision_block(None, ["x"]) == ""
    assert build_revision_block({"headline": "x"}, []) == ""


def test_publish_blocks_draft_that_fails_language_gate():
    row = {
        "id": "story-1",
        "status": "image_generated",
        "canonical_url": "https://opindia.com/x",
        "draft_id": "draft-1",
        "headline": "হনুমভজন বিতর্কে এনএইচআরসি",
        "dek": "ডেক",
        "body_paragraphs": ["পুলিশকর্মী সাসপেন্ড।" + " বিস্তারিত" * 60],
        "confirmed_facts": ["পুলিশকর্মী সাসপেন্ড"],
        "official_statements": [],
        "summary_english": "",
        "image_id": "img-1",
        "path": None,
    }
    conn = _Conn(row)
    result = run_publish(conn, _Settings(), story_id="story-1")
    assert result["blocked"] == "language_gate"
    assert "bad_spelling:হনুমভজন→হনুমান ভজন" in result["reasons"]
    assert "bad_transliteration:এনএইচআরসি→NHRC" in result["reasons"]
    assert any("SET status='revision_required'" in s for s in conn.sql)
