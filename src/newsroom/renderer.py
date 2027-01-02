"""Render a Bengali news card to PNG (1080x1350).

Default renderer: headless Edge/Chromium (system-installed). $0, no API.
Template: center-aligned editorial card with the Hindu Watch diya logo at the
top, bold red Bengali headline, black body paragraphs, a thin rule and a
source line. Fonts and logo are bundled under assets/ and inlined so Windows
and GitHub Actions render identically.
"""

from __future__ import annotations

import base64
import os
import struct
import subprocess
import tempfile
from functools import cache
from pathlib import Path
from urllib.parse import urlparse

from .config import Settings
from .db import enqueue

W, H = 1080, 1350
PAD_X, PAD_TOP, PAD_BOTTOM = 54, 22, 118
CONTENT_W = W - 2 * PAD_X
LOGO_H = 169
BRAND = "HINDU WATCH"


def card_paragraphs(dek: str, body: list[str]) -> list[str]:
    """Choose the centered paragraphs for the card, preferring the writer's body.

    The template has four body paragraphs; a short body is topped up with the
    dek so a card never looks empty. When the body already has four paragraphs
    the dek stays in the Telegram caption rather than making the card denser.
    """
    paras = [p for p in body if p][:4]
    if len(paras) < 4 and dek:
        paras = [dek, *paras][:4]
    return paras


def _asset_path(name: str) -> Path:
    candidates = [
        Path(__file__).resolve().parents[2] / "assets" / name,
        Path.cwd() / "assets" / name,
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise RuntimeError(f"missing card asset: assets/{name}")


@cache
def _data_uri(name: str, mime: str) -> str:
    raw = _asset_path(name).read_bytes()
    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"


_PUBLISHERS = {
    "opindia.com": "OpIndia",
    "organiser.org": "Organiser",
    "hindustantimes.com": "Hindustan Times",
    "timesofindia.indiatimes.com": "Times of India",
    "indiatimes.com": "Times of India",
    "indianexpress.com": "Indian Express",
    "news18.com": "News18",
    "indiatoday.in": "India Today",
    "ndtv.com": "NDTV",
    "republicworld.com": "Republic",
    "zeenews.india.com": "Zee News",
    "abplive.com": "ABP Live",
    "aajtak.in": "Aaj Tak",
    "tfipost.com": "TFI Post",
    "swarajyamag.com": "Swarajya",
}


def _publisher_name(src: str) -> str:
    s = (src or "").strip()
    if not s:
        return ""
    if "://" not in s:
        return s
    host = urlparse(s).netloc.lower().split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    for domain, label in _PUBLISHERS.items():
        if host == domain or host.endswith("." + domain):
            return label
    root = host.split(".")[0] if host else ""
    return root[:1].upper() + root[1:]


def source_label(src: str) -> str:
    """Template footer line: 'Source: Publisher | https://...'."""
    s = (src or "").strip()
    if not s:
        return "Source"
    if "://" not in s:
        return f"Source: {s}"
    publisher = _publisher_name(s)
    return f"Source: {publisher} | {s}" if publisher else f"Source: {s}"


# Runs in the browser after fonts and logo are ready. Measures the real
# Bengali wrapping instead of guessing from character counts. The headline
# takes the largest size that holds two lines (three if two is impossible),
# the body fills the remaining column from the largest size that fits, and
# only as a last resort drops trailing paragraphs or trims.
FIT_SCRIPT = r"""
<script>
(async () => {
  try {
    if (document.fonts && document.fonts.ready) await document.fonts.ready;
    const card = document.getElementById('card');
    const h1 = document.getElementById('headline');
    const body = document.getElementById('body');
    const logo = document.getElementById('logo');
    const footer = document.getElementById('footer');
    const spacer = document.getElementById('spacer');
    try { if (logo && logo.decode) await logo.decode(); } catch (e) {}

    const cs = getComputedStyle(card);
    const inner = card.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    const logoS = getComputedStyle(logo);
    const logoTotal = logo.getBoundingClientRect().height + parseFloat(logoS.marginBottom || '0');
    const footerH = footer.getBoundingClientRect().height;
    const spacerMin = parseFloat(getComputedStyle(spacer).minHeight || '0');
    const available = inner - logoTotal - footerH - spacerMin;

    const HL_LH = 1.2;
    const setH = (s) => { h1.style.fontSize = s + 'px'; };
    const hLines = (s) => {
      setH(s);
      return Math.max(1, Math.round(h1.getBoundingClientRect().height / (s * HL_LH)));
    };
    let hSize = null;
    for (let s = 110; s >= 76; s -= 1) {
      if (hLines(s) <= 2) { hSize = s; break; }
    }
    if (hSize === null) {
      for (let s = 96; s >= 72; s -= 1) {
        if (hLines(s) <= 3) { hSize = s; break; }
      }
    }
    if (hSize === null) hSize = 72;
    setH(hSize);
    const maxHeadline = Math.max(120, available - 140);
    while (hSize > 36) {
      const h1Box = h1.getBoundingClientRect().height
        + parseFloat(getComputedStyle(h1).marginBottom || '0');
      if (h1Box <= maxHeadline) break;
      hSize -= 2;
      setH(hSize);
    }
    const h1Total = h1.getBoundingClientRect().height
      + parseFloat(getComputedStyle(h1).marginBottom || '0');
    const bodyAvail = Math.max(120, available - h1Total);

    const paras = Array.from(body.querySelectorAll('p'));
    const setB = (s) => { paras.forEach((p) => { p.style.fontSize = s + 'px'; }); };
    const bodyH = (s) => { setB(s); return body.getBoundingClientRect().height; };
    const search = (lo, hi) => {
      for (let s = hi; s >= lo - 1e-6; s -= 0.5) {
        if (bodyH(s) <= bodyAvail) return s;
      }
      return null;
    };

    let bSize = search(28, 44);
    if (bSize === null) {
      while (paras.length > 1) {
        const last = paras.pop();
        last.style.display = 'none';
        bSize = search(28, 44);
        if (bSize !== null) break;
      }
      if (bSize === null) bSize = search(20, 28);
      if (bSize === null) {
        const p = paras[0];
        bSize = 20;
        if (p) {
          let t = p.textContent || '';
          while (t.length > 40 && bodyH(bSize) > bodyAvail) {
            t = t.slice(0, Math.floor(t.length * 0.9)).replace(/[ ,;।]+$/, '');
            p.textContent = t + '…';
          }
        }
      }
    }
    setB(bSize);
    document.documentElement.dataset.h = String(hSize);
    document.documentElement.dataset.b = String(bSize);
  } catch (e) {
    document.documentElement.dataset.fiterr = String(e);
  }
})();
</script>
"""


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
    paragraphs = card_paragraphs(dek, body)
    paras = "".join(f"<p>{_esc(x)}</p>" for x in paragraphs)
    logo = _data_uri("logo.png", "image/png")
    serif = _data_uri("fonts/NotoSerifBengali.ttf", "font/ttf")
    sans = _data_uri("fonts/NotoSansBengali.ttf", "font/ttf")
    footer = _esc(source_label(source))
    return f"""<!doctype html><html lang="bn"><head><meta charset="utf-8">
<style>
  @font-face{{font-family:'HWSerif';src:url({serif}) format('truetype');
             font-weight:100 900;font-style:normal;}}
  @font-face{{font-family:'HWSans';src:url({sans}) format('truetype');
             font-weight:100 900;font-style:normal;}}
  *{{box-sizing:border-box;margin:0;padding:0}}
  html,body{{width:{W}px;height:{H}px;}}
  body{{background:#FFFFFF;color:#000000;overflow:hidden;
       font-family:'HWSans','Nirmala UI','Noto Sans Bengali',sans-serif;}}
  .card{{width:{W}px;height:{H}px;padding:{PAD_TOP}px {PAD_X}px {PAD_BOTTOM}px;
        display:flex;flex-direction:column;align-items:center;text-align:center;
        overflow:hidden;}}
  .logo{{height:{LOGO_H}px;width:auto;display:block;flex:none;margin-bottom:28px;}}
  h1{{font-family:'HWSerif','Noto Serif Bengali',serif;font-weight:800;
      font-size:100px;line-height:1.2;color:#AA0201;margin:0 0 0.24em;
      letter-spacing:0;}}
  .body{{width:100%;}}
  .body p{{font-size:38px;line-height:1.46;color:#000000;margin:0;}}
  .body p + p{{margin-top:0.5em;}}
  .spacer{{flex:1 1 auto;min-height:26px;}}
  .footer{{width:100%;border-top:2px solid #D7D7D7;padding-top:10px;
          font-size:24px;line-height:1.35;color:#464646;white-space:nowrap;
          overflow:hidden;text-overflow:ellipsis;flex:none;}}
</style></head>
<body><div class="card" id="card">
  <img class="logo" id="logo" src="{logo}" alt="{BRAND}">
  <h1 id="headline">{_esc(headline)}</h1>
  <div class="body" id="body">{paras}</div>
  <div class="spacer" id="spacer"></div>
  <div class="footer" id="footer">{footer}</div>
</div>{FIT_SCRIPT}</body></html>"""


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
            "--virtual-time-budget=4000",
            "--run-all-compositor-stages-before-draw",
            f"--screenshot={out}", f"--window-size={W},{H}",
            "--force-device-scale-factor=1",
            html_path.as_uri(),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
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
    source = str(sources[0]) if sources else ""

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
