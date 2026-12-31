# Decisions

Short records of choices that are easy to get wrong later.

## 2026-12-31 — No Redis, no Celery

The queue is a table. `SELECT ... FOR UPDATE SKIP LOCKED` gives concurrent
workers without a broker, and a job survives a crashed runner by design.
Celery would add a service, a second source of truth and a class of bugs
(task lost between broker and result backend) we do not need.

## 2026-12-31 — Blood Browser fetches, Chromium renders

Blood Browser is a from-scratch engine: ~28 MiB and 3.8 s per 933-page crawl
against headless Chromium's ~964 MiB and 14 s. That is the right engine for
research. It is the wrong engine for the published PNG, because its own
limitations page states CSS and layout are incomplete and that line breaks
depend on font availability — Bengali conjuncts and reph forms are exactly
where that shows. The render path stays Chromium until a pixel-level A/B on
real Bengali copy says otherwise.

## 2026-12-31 — Public repo

Free CI minutes are only unlimited on public repositories, and free compute is
what makes 24/7 possible without a card. No credential ever enters the repo;
all secrets live in Actions secrets.

## 2026-12-31 — Images on a `media` branch

Instagram publishing needs a public HTTPS URL for the image, not a file upload
from disk. Committing renders to `media/` gives a stable, free, public URL and
an audit trail of every image ever published.

## 2026-12-31 (revised) — Blood Browser *can* render Bengali

The earlier caution in this file was based on the vendor's limitations page,
so it was tested instead of assumed. Blood Browser 0.1.14, Noto Sans Bengali
variable font, 1080x1350 viewport:

- `ক্ষ জ্ঞ র্য দ্ধ ঞ্চ ন্ত্র স্থ হ্ম ্র` all shape correctly. Conjuncts form, the
  reph sits where it should, matras position correctly.
- Line breaking follows the 1080px box.
- `--full-page` from a 1280x720 viewport **clipped the headline's ascenders**.
  At `--viewport 1080x1350 --scale 1` the same page renders fully. The clip is
  a capture-size artefact, not a shaping bug.
- The bold weight did not apply: the variable font's default instance was used.
  Ship static weight files (NotoSansBengali-Bold.ttf) rather than the variable
  font for the render path.

Conclusion: Chromium is no longer *required* for the PNG. The render path keeps
a Chromium fallback and Phase 6 still runs a pixel A/B before the default
flips, because one good page is not a typesetting guarantee.
