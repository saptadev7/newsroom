"""Render a Bengali news card to PNG (1080x1350).

Default renderer: headless Edge/Chromium (system-installed). $0, no API.
Bengali shaping relies on system fonts (Nirmala UI on Windows; Noto Sans Bengali if present).
"""

from __future__ import annotations

import os
import struct
import subprocess
import tempfile
from pathlib import Path

from .config import Settings
from .db import enqueue

W, H = 1080, 1350
PAD_X, PAD_TOP, PAD_BOTTOM = 72, 72, 56
CONTENT_W = W - 2 * PAD_X
BRAND = "HINDU WATCH"

# (headline, dek, body) in px. The card picks the largest tier that fits, then
# drops trailing paragraphs, then trims characters. A card that runs past the
# bottom edge is a broken card: the last thing a reader sees must not be a
# half-sentence sliced by the frame.
TIERS: tuple[tuple[int, int, int], ...] = (
    (66, 34, 32),
    (58, 31, 29),
    (52, 28, 26),
    (46, 25, 23),
    (41, 23, 21),
)


def _lines(text: str, px: int) -> int:
    """Rough line count for Bengali text at `px` inside the content column."""
    if not text:
        return 0
    per_line = max(8, int(CONTENT_W / (px * 0.56)))
    return max(1, -(-len(text) // per_line))


def _est_height(headline: str, dek: str, body: list[str], tier: tuple[int, int, int]) -> int:
    h1, dp, bp = tier
    used = PAD_TOP + PAD_BOTTOM
    used += 28 + 28          # eyebrow + its margin
    used += 6 + 36           # rule + margin
    used += int(h1 * 1.18 * _lines(headline, h1)) + 28
    if dek:
        used += int(dp * 1.45 * _lines(dek, dp)) + 34
    for para in body:
        used += int(bp * 1.6 * _lines(para, bp)) + 22
    used += 70               # footer + rule
    return used


def fit_body(
    headline: str, dek: str, body: list[str]
) -> tuple[tuple[int, int, int], list[str], bool]:
    """Return (tier, paragraphs, truncated) that fit inside the card."""
    paragraphs = [p for p in body if p][:4]
    for tier in TIERS:
        if _est_height(headline, dek, paragraphs, tier) <= H:
            return tier, paragraphs, False

    # Still too tall at the smallest tier: drop trailing paragraphs first, so a
    # card always ends on a complete thought rather than mid-sentence.
    smallest = TIERS[-1]
    while len(paragraphs) > 1:
        paragraphs = paragraphs[:-1]
        if _est_height(headline, dek, paragraphs, smallest) <= H:
            return smallest, paragraphs, True

    # One paragraph still too tall: trim characters with an ellipsis.
    if paragraphs:
        para = paragraphs[0]
        while len(para) > 80 and _est_height(headline, dek, [para], smallest) > H:
            para = para[: int(len(para) * 0.85)].rstrip()
        return smallest, [para.rstrip(" ,;।") + "…"], True
    return smallest, [], True


def _edge() -> str | None:
    for p in [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/usr/bin/chromium-browser",
        "/usr/bin/chromium",
        "/usr/bin/google-chrome",
    ]:
        if os.path.exists(p):
            return p
    return None


def _html(headline: str, dek: str, body: list[str], source: str) -> str:
    (h1, dp, bp), paragraphs, truncated = fit_body(headline, dek, body)
    paras = "".join(f"<p>{_esc(x)}</p>" for x in paragraphs)
    note = " · সংক্ষিপ্ত" if truncated else ""
    return f"""<!doctype html><html lang="bn"><head><meta charset="utf-8">
<style>
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{width:{W}px;height:{H}px;background:#F6F3EE;color:#1A1A18;overflow:hidden;
       font-family:'Nirmala UI','Noto Sans Bengali','Vrinda',sans-serif;}}
  .card{{padding:{PAD_TOP}px {PAD_X}px {PAD_BOTTOM}px;height:100%;display:flex;
        flex-direction:column;}}
  .eyebrow{{font-size:28px;letter-spacing:2px;color:#B04A2A;font-weight:700;margin-bottom:28px;}}
  .rule{{width:96px;height:6px;background:#B04A2A;margin-bottom:36px;}}
  h1{{font-size:{h1}px;line-height:1.18;font-weight:700;margin-bottom:28px;}}
  .dek{{font-size:{dp}px;line-height:1.45;color:#3A3A36;margin-bottom:34px;}}
  .body p{{font-size:{bp}px;line-height:1.6;color:#2A2A28;margin-bottom:22px;}}
  .spacer{{flex:1;min-height:8px}}
  .footer{{font-size:24px;color:#6A6A64;border-top:2px solid #D8D2C8;padding-top:22px;
           display:flex;justify-content:space-between;gap:24px;}}
</style></head>
<body><div class="card">
  <div class="eyebrow">{BRAND}</div>
  <div class="rule"></div>
  <h1>{_esc(headline)}</h1>
  <div class="dek">{_esc(dek)}</div>
  <div class="body">{paras}</div>
  <div class="spacer"></div>
  <div class="footer"><span>{_esc(source)}</span><span>যাচাইকৃত খবর{note}</span></div>
</div></body></html>"""


def _esc(s: str) -> str:
    return (s or "").replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")


def png_size(path: Path) -> tuple[int, int] | None:
    try:
        b = path.read_bytes()
        if b[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        w, h = struct.unpack(">II", b[16:24])
        return w, h
    except Exception:
        return None


def render_html_to_png(html: str, out: Path) -> Path:
    browser = _edge()
    if not browser:
        raise RuntimeError("no headless browser found (Edge/Chromium)")
    out = out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        html_path = Path(td) / "card.html"
        html_path.write_text(html, encoding="utf-8")
        cmd = [
            browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--no-sandbox", "--disable-dev-shm-usage",
            f"--screenshot={out}", f"--window-size={W},{H}",
            "--force-device-scale-factor=1",
            html_path.as_uri(),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if proc.returncode != 0 or not out.exists():
            raise RuntimeError(f"render failed: {(proc.stderr or proc.stdout)[-400:]}")
    return out


def upload_render(path: Path, key: str, settings: Settings) -> str | None:
    """Optional R2/S3-compatible upload. Returns public URL or None when not configured."""
    endpoint = (os.getenv("R2_ENDPOINT") or "").strip()
    bucket = (os.getenv("R2_BUCKET") or "").strip()
    public_base = (os.getenv("R2_PUBLIC_BASE") or "").strip().rstrip("/")
    access = (os.getenv("R2_ACCESS_KEY_ID") or "").strip()
    secret = (os.getenv("R2_SECRET_ACCESS_KEY") or "").strip()
    if not (endpoint and bucket and public_base and access and secret):
        return None
    # Minimal S3 PUT with boto3 if available; else skip (keeps $0/no hard dep).
    try:
        import boto3
        s3 = boto3.client("s3", endpoint_url=endpoint,
                          aws_access_key_id=access, aws_secret_access_key=secret)
        s3.upload_file(str(path), bucket, key, ExtraArgs={"ContentType": "image/png"})
        return f"{public_base}/{key}"
    except Exception:
        return None


def run_render(conn, settings: Settings, draft_id) -> dict:
    row = conn.execute(
        """SELECT d.id, d.story_id, d.headline, d.dek, d.body_paragraphs, d.sources
           FROM content_drafts d WHERE d.id=%s""",
        (draft_id,),
    ).fetchone()
    if not row:
        return {"skipped": "draft no longer exists", "draft_id": str(draft_id)}
    body = row["body_paragraphs"]
    if isinstance(body, str):
        import json as _json
        body = _json.loads(body)
    sources = row["sources"]
    if isinstance(sources, str):
        import json as _json
        sources = _json.loads(sources)
    source = (sources[0] if sources else "source")[:80]

    html = _html(row["headline"], row["dek"] or "", body, source)
    out = Path("out") / "renders" / f"{row['story_id']}-{row['id']}.png"
    render_html_to_png(html, out)

    size = png_size(out)
    ok = size == (W, H) and out.stat().st_size > 10_000
    public_url = upload_render(out, f"renders/{out.name}", settings) if ok else None
    conn.execute(
        """INSERT INTO generated_images
               (draft_id, page_no, attempt, path, public_url, width, height, status)
           VALUES (%s,1,1,%s,%s,%s,%s,%s)
           ON CONFLICT (draft_id, page_no, attempt) DO UPDATE SET path=EXCLUDED.path,
             public_url=COALESCE(EXCLUDED.public_url, generated_images.public_url),
             width=EXCLUDED.width, height=EXCLUDED.height, status=EXCLUDED.status""",
        (row["id"], str(out), public_url, (size or (0, 0))[0], (size or (0, 0))[1],
         "passed" if ok else "failed"),
    )
    if ok:
        conn.execute("UPDATE stories SET status='image_generated' WHERE id=%s", (row["story_id"],))
        # Auto-enqueue publish job so the pipeline continues end-to-end.
        enqueue(
            conn,
            "publish",
            {"story_id": str(row["story_id"])},
            dedupe_key=f"publish:{row['story_id']}",
        )
    else:
        conn.execute(
            "UPDATE stories SET status='quality_check_failed' WHERE id=%s",
            (row["story_id"],),
        )
    return {"draft_id": str(draft_id), "path": str(out), "size": size, "ok": ok}
