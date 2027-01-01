"""Agent Reach Cloud client: read a page as Markdown when plain HTTP is blocked.

Indian news sites answer a datacenter IP with 403s, cookie walls, or a stub page
of a few hundred characters. Agent Reach (https://agent-reach.ai) returns the
article as clean Markdown instead. It is optional and paid per call, so this
module is deliberately conservative:

* nothing happens unless `AGENT_REACH_API_KEY` is set,
* a hard daily cap (`agent_reach_daily_cap`, 20 free reads/day) is enforced from
  the database before any request is made,
* every attempt is logged in `agent_reach_usage`, so cost is auditable,
* a failure returns None and the caller keeps its ordinary HTTP result.

Transport is the documented MCP endpoint: one stateless JSON-RPC POST.
"""

from __future__ import annotations

import json
import re

import httpx

from .config import Settings

# Free allowance that ships with a topped-up wallet; see the pricing page.
DEFAULT_CAP = 20


class AgentReachError(RuntimeError):
    pass


def enabled(settings: Settings) -> bool:
    return bool((settings.agent_reach_api_key or "").strip())


# --- pure helpers (unit tested, no network) ---------------------------------


def parse_payload(raw: str) -> dict:
    """Accept either a plain JSON body or an SSE stream, return the JSON-RPC reply."""
    text = (raw or "").strip()
    if not text:
        raise AgentReachError("empty response")
    if not text.startswith("{"):
        # Streamable HTTP may answer with `event: message` / `data: {...}` frames.
        frames = [
            line[len("data:"):].strip()
            for line in text.splitlines()
            if line.startswith("data:")
        ]
        if not frames:
            raise AgentReachError(f"unreadable response: {text[:120]}")
        text = frames[-1]
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise AgentReachError(f"invalid JSON: {text[:120]}") from exc


def tool_text(reply: dict) -> str:
    """Pull the text out of a `tools/call` result."""
    if reply.get("error"):
        raise AgentReachError(str(reply["error"])[:300])
    result = reply.get("result") or {}
    if result.get("isError"):
        raise AgentReachError(str(result)[:300])
    chunks: list[str] = []
    for part in result.get("content") or []:
        if isinstance(part, dict) and part.get("type") == "text":
            chunks.append(str(part.get("text") or ""))
    text = "\n".join(chunks).strip()
    if not text:
        raise AgentReachError("no text in result")
    # Some tools answer with a JSON document rather than prose.
    if text.startswith("{"):
        try:
            doc = json.loads(text)
        except json.JSONDecodeError:
            return text
        for key in ("markdown", "content", "text", "body"):
            if isinstance(doc.get(key), str) and doc[key].strip():
                return doc[key]
    return text


_MD_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_MD_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_MD_TAG = re.compile(r"<[^>]+>")
_MD_MARKS = re.compile(r"[*_`>#|]+")
_RULE = re.compile(r"^\s*[-=]{3,}\s*$")


def markdown_to_text(md: str, max_chars: int = 7000) -> str:
    """Flatten article Markdown to the paragraphs the researcher actually reads."""
    out: list[str] = []
    for line in (md or "").splitlines():
        line = _MD_IMAGE.sub("", line)
        line = _MD_LINK.sub(r"\1", line)
        line = _MD_TAG.sub(" ", line)
        line = _MD_MARKS.sub(" ", line).strip()
        if not line or _RULE.match(line):
            continue
        out.append(re.sub(r"\s{2,}", " ", line))
    return "\n".join(out)[:max_chars]


def under_cap(cap: int, used_today: int) -> bool:
    return used_today < cap


# --- transport ---------------------------------------------------------------


def _rpc(settings: Settings, tool: str, arguments: dict) -> dict:
    url = (settings.agent_reach_mcp_url or "https://agent-reach.ai/mcp/").strip()
    r = httpx.post(
        url,
        headers={
            "Authorization": f"Bearer {settings.agent_reach_api_key.strip()}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        },
        timeout=float(settings.agent_reach_timeout_seconds),
    )
    if r.status_code in (401, 403):
        raise AgentReachError(f"not authorized ({r.status_code}); check AGENT_REACH_API_KEY")
    if r.status_code == 429:
        raise AgentReachError("rate limited (429); backing off")
    if r.status_code >= 400:
        raise AgentReachError(f"http {r.status_code}: {r.text[:200]}")
    return parse_payload(r.text)


def _used_today(conn) -> int:
    """Reads already spent today. A missing table reads as 0, never as a crash."""
    if conn is None:
        return 0
    try:
        row = conn.execute(
            """SELECT count(*) AS n FROM agent_reach_usage
               WHERE created_at >= date_trunc('day', now())"""
        ).fetchone()
        return int(row["n"]) if row else 0
    except Exception:  # noqa: BLE001 - a diagnostic table must not break research
        return 0


def _record(conn, kind: str, target: str, ok: bool, error: str | None = None) -> None:
    if conn is None:
        return
    try:
        conn.execute(
            """INSERT INTO agent_reach_usage (kind, target, ok, error)
               VALUES (%s, %s, %s, %s)""",
            (kind, target[:1000], ok, (error or None) and error[:500]),
        )
    except Exception:  # noqa: BLE001
        pass


def read_url(conn, settings: Settings, url: str) -> str | None:
    """Return article text for `url`, or None when unavailable/over budget."""
    if not enabled(settings):
        return None
    cap = settings.agent_reach_daily_cap or DEFAULT_CAP
    if not under_cap(cap, _used_today(conn)):
        return None
    try:
        reply = _rpc(settings, "read", {"target": url})
        text = markdown_to_text(tool_text(reply))
    except (AgentReachError, httpx.HTTPError) as exc:
        _record(conn, "read", url, False, f"{type(exc).__name__}: {exc}")
        return None
    _record(conn, "read", url, True)
    return text or None


def search(conn, settings: Settings, query: str, *, platform: str = "web") -> list[dict]:
    """Web search results as [{title, url, snippet}].

    The exact argument schema is whatever `tools/list` reports for this account,
    so anything unexpected degrades to an empty list instead of failing a job.
    """
    if not enabled(settings):
        return []
    cap = settings.agent_reach_daily_cap or DEFAULT_CAP
    if not under_cap(cap, _used_today(conn)):
        return []
    try:
        reply = _rpc(settings, "search", {"query": query, "platform": platform})
        raw = tool_text(reply)
    except (AgentReachError, httpx.HTTPError) as exc:
        _record(conn, "search", query, False, f"{type(exc).__name__}: {exc}")
        return []
    _record(conn, "search", query, True)

    items: list[dict] = []
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError:
        return []
    for row in doc.get("results") or doc.get("items") or []:
        if not isinstance(row, dict):
            continue
        link = row.get("url") or row.get("link")
        if not link:
            continue
        items.append(
            {
                "title": str(row.get("title") or "")[:300],
                "url": str(link),
                "snippet": str(row.get("snippet") or row.get("description") or "")[:500],
            }
        )
    return items[:20]
