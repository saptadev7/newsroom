"""Agent Reach parsing and budget rules, with no network and no database."""

from __future__ import annotations

import json

import pytest

from newsroom.agent_reach import (
    AgentReachError,
    markdown_to_text,
    parse_payload,
    tool_text,
    under_cap,
)


def test_plain_json_reply_is_parsed():
    assert parse_payload('{"jsonrpc":"2.0","id":1,"result":{}}')["id"] == 1


def test_sse_reply_takes_the_last_frame():
    raw = (
        "event: message\n"
        'data: {"jsonrpc":"2.0","id":1,"result":{"first":true}}\n'
        "\n"
        "event: message\n"
        'data: {"jsonrpc":"2.0","id":1,"result":{"last":true}}\n'
    )
    assert parse_payload(raw)["result"] == {"last": True}


def test_empty_reply_is_an_error():
    with pytest.raises(AgentReachError):
        parse_payload("   ")


def test_unreadable_body_is_an_error():
    with pytest.raises(AgentReachError):
        parse_payload("upstream connect error")


def test_tool_text_joins_text_parts():
    reply = {
        "result": {
            "content": [
                {"type": "text", "text": "# Headline"},
                {"type": "image", "data": "…"},
                {"type": "text", "text": "Body."},
            ]
        }
    }
    assert tool_text(reply) == "# Headline\nBody."


def test_tool_text_unwraps_a_json_document():
    doc = {"markdown": "Real article body."}
    reply = {"result": {"content": [{"type": "text", "text": json.dumps(doc)}]}}
    assert tool_text(reply) == "Real article body."


def test_error_reply_raises_instead_of_returning_empty():
    with pytest.raises(AgentReachError):
        tool_text({"error": {"code": -32600, "message": "bad request"}})
    with pytest.raises(AgentReachError):
        tool_text({"result": {"isError": True, "content": []}})


def test_markdown_is_flattened_for_the_researcher():
    md = (
        "![cover](https://cdn.example/x.jpg)\n"
        "# Temple attacked in Bengal\n"
        "\n"
        "Police said **three** men were named in the [FIR](https://x/y).\n"
        "---\n"
        "> Read more\n"
    )
    out = markdown_to_text(md)
    assert "Temple attacked in Bengal" in out
    assert "three" in out
    assert "FIR" in out
    assert "https://" not in out
    assert "---" not in out


def test_markdown_is_truncated_to_the_budget():
    assert len(markdown_to_text("word " * 5000, max_chars=100)) == 100


def test_cap_is_a_hard_stop():
    assert under_cap(20, 19) is True
    assert under_cap(20, 20) is False
    assert under_cap(20, 200) is False
