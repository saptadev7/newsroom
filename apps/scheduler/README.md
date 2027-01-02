# Newsroom scheduler

Cloudflare Worker with a cron trigger that calls the GitHub Actions
`workflow_dispatch` API for `.github/workflows/tick.yml` every 30 minutes
(03:30–17:30 UTC = 09:00–23:00 IST). This keeps the pipeline running when the
Windows machine is asleep, without depending on GitHub's unreliable scheduler.

## Deploy

```bash
cd apps/scheduler
npx wrangler deploy
npx wrangler secret put GH_TOKEN   # fine-grained PAT: Actions read/write on saptadev7/newsroom
```

Verify manually:

```bash
curl https://newsroom-scheduler.<account>.workers.dev/
```

## Notes

- The workflow already declares `workflow_dispatch`, so no repo change is needed.
- Dispatches are deduped by the workflow's `concurrency` group, and the tick
  itself is safe to overlap (FOR UPDATE SKIP LOCKED).
- Cron runs in UTC; `*/30 3-17 * * *` is 09:00–23:30 IST every 30 minutes.
