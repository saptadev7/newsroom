# Progress

Resume here. Update this file at the end of every working session.

## Status

| Phase | Scope | State |
| --- | --- | --- |
| 0 | Repo, schema, queue, tick, providers, first green run | **done** |
| 1 | Worker API + dashboard shell (approve from phone) | next |
| 2 | Discovery: RSS/Atom, Google News RSS, GDELT, dedupe | not started |
| 3 | Research + verification agents | not started |
| 4 | Provider router with fallback, quota accounting, agent_runs | not started |
| 5 | Bengali writing + editorial review loop | not started |
| 6 | PNG renderer (Blood Browser default, Chromium fallback) + QA | not started |
| 7 | Instagram publisher (Meta Graph) | not started |
| 8 | Hardening: DLQ, backups, restart soak | not started |

## Phase 0 — done, each item proven

- [x] Public repo `github.com/saptadev7/newsroom`, uv + hatchling
- [x] `0001_init.sql` on Neon (Singapore); re-runs are no-ops
- [x] Queue: atomic claim, retry+backoff, dead-letter, stale-lease recovery
- [x] 27 tests green (22 pure logic, 5 integration against Neon)
- [x] CI run 52976521612: migrate + tick + heartbeat written by the runner
- [x] Secrets in Actions: DATABASE_URL, GEMINI_API_KEY, OPENROUTER_API_KEY, GROQ_API_KEY
- [x] Providers verified with real Bengali (Gemini + Groq). OpenRouter free is a
      last resort only.
- [x] Blood Browser 0.1.14 in WSL, Bengali shaping confirmed, registered as MCP
- [x] `scripts/status.py` for queue/worker truth without a dashboard

## Known gaps (deliberate, tracked)

- Blood Browser is not used by the renderer yet; Phase 6 runs the pixel A/B.
- OpenRouter free models return empty `content` (reasoning tokens) — the router
  must treat empty content as failure. Phase 4.
- Workflows are committed via the web UI: the active gh token lacks
  `workflow` scope. `gh auth refresh -s workflow` fixes it if needed.
- `keepalive.yml` is excluded locally until that scope exists, so scheduled
  ticks could be disabled after 60 days. Tracked in Phase 8.

## Next action

Phase 1: Cloudflare Worker API (`/stories`, `/approve`) + Next.js dashboard,
reading the queue and approving a draft. Gate: cold start → login → approve from
a phone.
