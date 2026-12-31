# Progress

Resume here. Update this file at the end of every working session.

## Status

| Phase | Scope | State |
| --- | --- | --- |
| 0 | Repo, schema, queue, tick, first green run | **done** |
| 1 | Auth, dashboard shell, story browser | next |
| 2 | Discovery: RSS/Atom, Google News RSS, GDELT, dedupe | not started |
| 3 | Research + verification agents | not started |
| 4 | Provider router with fallback and quota accounting | not started |
| 5 | Bengali writing + editorial review loop | not started |
| 6 | PNG renderer (Chromium) + geometric QA | not started |
| 7 | Instagram publisher (Meta Graph) | not started |
| 8 | Hardening: DLQ, backups, restart soak | not started |

## Phase 0 - complete

Proven, not assumed:

- [x] Repo public at `github.com/saptadev7/newsroom`, uv + hatchling
- [x] `0001_init.sql` applied to Neon (Singapore), idempotent on re-run
- [x] Queue: atomic claim, retry with backoff, dead-letter, stale-lease recovery
- [x] 27 tests green (22 pure-logic, 5 integration against real Neon)
- [x] `newsroom tick` runs in CI: run 52976521612, migrate + tick + heartbeat row
- [x] `DATABASE_URL` in Actions secrets (no credential in the repo)
- [x] Dashboard-free truth: `scripts/status.py` prints workers and queue state

## Deliberate deviations

- **No simhash.** Measured: real duplicates scored 0.59-0.80 lexically while
  "approves"/"rejects" scored 0.54. No threshold separates them, so the code
  ships an explicit two-stage design (identity, then candidacy + adjudicator).
  See `normalize.py` docstring and `test_antonym_headlines_are_also_candidates`.
- **No Redis/Celery.** See `docs/DECISIONS.md`.
- **Workflows committed via the web UI** because the active gh token has no
  `workflow` scope. Workflow edits from the CLI need
  `gh auth refresh -s workflow` first.

## Next action

Phase 1: Cloudflare Worker API + Next.js dashboard (read the queue, approve a
story), then Phase 2 discovery behind the same tick.
