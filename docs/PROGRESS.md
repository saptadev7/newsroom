# Progress

Resume here. Update this file at the end of every working session.

## Status

| Phase | Scope | State |
| --- | --- | --- |
| 0 | Repo, schema, queue, tick, first green run | **in progress** |
| 1 | Auth, dashboard shell, story browser | not started |
| 2 | Discovery: RSS/Atom, Google News RSS, GDELT, dedupe | not started |
| 3 | Research + verification agents | not started |
| 4 | Provider router with fallback and quota accounting | not started |
| 5 | Bengali writing + editorial review loop | not started |
| 6 | PNG renderer (Chromium) + geometric QA | not started |
| 7 | Instagram publisher (Meta Graph) | not started |
| 8 | Hardening: DLQ, backups, restart soak | not started |

## Phase 0 log

- [x] Repo skeleton on `D:\newsroom`, uv-managed, hatchling build
- [x] `normalize.py` with canonical URLs, simhash, fingerprinting + tests
- [x] `0001_init.sql`: jobs, sources, stories, research, claims, drafts,
      reviews, images, approvals, publications, agent_runs, settings
- [x] `tick`: lease recovery, atomic claim, retry with backoff, dead-letter
- [x] Fetcher abstraction: http / blood / playwright
- [ ] Neon project connected, migrations applied
- [ ] Blood Browser installed in WSL + registered as an MCP server
- [ ] Model keys in Actions secrets
- [ ] First green Actions run

## Next action

Connect Neon, run `newsroom migrate`, then `newsroom enqueue noop` +
`newsroom tick` to prove the queue end to end before any agent code exists.
