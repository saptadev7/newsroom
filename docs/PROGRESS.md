# Progress

Resume here. Update this file at the end of every working session.

## Status

| Phase | Scope | State |
| --- | --- | --- |
| 0 | Repo, schema, queue, tick, providers, first green run | done |
| 1 | Worker (Next.js on Cloudflare via OpenNext) + dashboard, signed-cookie auth, approve path | done |
| 2 | Discovery: feeds, per-source cap, identity dedupe | done |
| 3 | Research + verification agents | not started |
| 4 | Provider router with fallback, quota accounting, agent_runs | not started |
| 5 | Bengali writing + editorial review loop | not started |
| 6 | PNG renderer (Blood Browser default, Chromium fallback) + QA | not started |
| 7 | Instagram publisher (Meta Graph) | not started |
| 8 | Hardening: DLQ, backups, restart soak, cron fallback | open |

## Phase 0 - complete

(As before: queue, schema, 27 tests, first green Actions run, provider verification, Blood Browser 0.1.14 in WSL + registered as MCP.)

## Phase 1 - complete

- apps/web: Next.js 15 (App Router, TypeScript, Tailwind 3) reading Neon
- Auth: single password, HMAC-signed httpOnly cookie (7 days)
- Dashboard: counts, pipeline status, story list with status chips,
  Bengali headline rendering, approve/reject on awaiting_approval only
- Approve writes an approvals row (auditable) and moves the story to
  approved/rejected - the next pipeline step can pick it up
- Proof: seeded a demo story, logged in, approved it, confirmed the DB row
- Deployed to Cloudflare Workers (OpenNext): https://newsroom.saptadevchatterjee13.workers.dev
- Deployed URL verified live: login, dashboard, data, approve

## Phase 2 - complete

- sources table drives everything; defaults seeded by a migrate (idempotent)
- parse_feed handles RSS/Atom/Google News (all RSS 2.0); GDELT/sitemap parsers pending
- run_discovery: per-source failure isolation, schedule advance, 20-item cap
- dedupe on url_hash, url+title fingerprint, and title_hash (syndication)
- proof: 40 items -> 40 stories -> re-run 0 new / 40 duplicates, 0 errors
- live dashboard reads the same rows: "40 stories tracked"

## Phase 3 - complete (core)

- Google News redirect stubs removed; direct publisher RSS feeds used (BBC, Hindu, IE, Al Jazeera)
- research.py: fetches article (resolves redirects), extracts text, Gemini extracts structured report, Groq verifies claims
- verification_claims + research_reports stored; story moves to verified/verification_failed
- discovery enqueues research jobs (dedupe_key research:<story_id>); handler registered
- proof: stories verified with claim-level support/contradiction counts (0 contradicted in sample)

## Phase 8 - partial

- QuotaError: rate-limit/quota LLM failures park the job for 6h (no retry burn/DLQ spiral)
- scripts/backup.py exports key tables to JSON (no pg_dump dependency)
- tick remains idempotent; failed stories don't stop the batch
- lease lowered to 240s (below 10-min cron); requeue_stale recovers dead workers (test added)
- repaired 24 stranded running research jobs
- still missing: real cron scheduler guarantee, alerts, restore drill

## Phase 7 - partial

- publisher.py: Meta Graph two-step publish (container -> publish), ONLY when META creds + public image URL exist
- no creds/public URL => clear PublishError (no silent post, no fake success)
- publications row recorded with draft uniqueness (idempotent)
- handler + CLI wired; not auto-enqueued (human approval gate remains)

## Phase 6 - partial

- renderer.py renders 1080x1350 Bengali HTML card via headless Edge/Chromium (system browser, $0)
- QA: PNG header size check + file size; status passed/failed recorded in generated_images
- handler + CLI wired; review approval enqueues render
- proof: rendered real draft to 1080x1350 PNG (ok=true)
- gaps: Blood Browser renderer path not wired; font bundling for CI; visual QA (overflow/contrast); upload/public URL

## Track B convergence (measured)

- 5 drafts generated; 4 reviewed, 1 pending (quota parked). 4/4 reviewed = needs_revision (factual:false).
- Root cause: writer added details outside confirmed facts (numbers/names/rescue details not in report).
- Fix applied: writer prompt/input restricted to confirmed_facts + official_statements only; shorter output.
- Next: rerun reviews/writes after quota resets; target >=3/5 approved.

## Phase 4 - partial

- llm.py: task->model chain, provider fallback, JSON parse/clean, agent_runs audit rows
- missing: real quota accounting/parking by provider budget, per-task configurable chains from settings table

Known gap: Google News links are news.google.com redirect stubs (removed from defaults).

## Known gaps (deliberate, tracked)

- Scheduled GitHub cron has not fired yet (30+ min for a new repo). The
  dashboard shows "last tick N min ago - late" which is the designed signal.
  Phase 8 must add a real scheduler (Cloudflare cron or an external pinger).
- Blood Browser is not used by the renderer yet; Phase 6 runs the pixel A/B.
- OpenRouter free models return empty content (reasoning tokens) - the router
  must treat empty content as failure. Phase 4.
- keepalive.yml is parked until the gh token gets the workflow scope.

## Next action

Phase 2: discovery (RSS/Atom, Google News RSS, GDELT) behind the same tick, with
duplicate detection (exact URL, title hash, and the candidate score in
normalize.py). Gate: 3 sources configured, 1 real story, duplicates merged.
