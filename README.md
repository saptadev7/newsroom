# Newsroom

An autonomous Bengali newsroom: discovery → research → verification → writing →
PNG rendering → human approval → Instagram.

It runs without a server you pay for and without your laptop being on.

## Stack

| Layer | Choice | Why |
| --- | --- | --- |
| Compute | GitHub Actions (`tick`, every 10 min) | Free, always on, real Ubuntu with fonts |
| Queue | Postgres `FOR UPDATE SKIP LOCKED` | No broker to crash; a job is a row |
| Database | Neon Postgres (free tier) | Durable state, survives every restart |
| Dashboard | Cloudflare Pages + Worker | Free, always awake, phone-friendly |
| Images | `media` branch of this repo | Free public HTTPS URL for Instagram |
| Models | Gemini free → OpenRouter free → Groq free | Configurable per task, no lock-in |
| Fetching | Blood Browser (default) → Chromium → HTTP | 34× less RAM than Chromium for research |

## Why it is reliable without a long-running worker

Every story's position in the pipeline is a column, not process memory. A tick
claims due jobs, does work, commits, and exits. Kill it mid-run and the lease
expires, the job returns to `pending`, and the next tick continues from the
story's stored status. Nothing is lost, nothing publishes twice
(`publications.draft_id` is unique).

## Layout

```
src/newsroom/        pipeline package (config, db, jobs, handlers, fetchers, agents)
db/migrations/       plain SQL, applied in filename order
tests/               unit tests for the pure logic (normalisation, hashing)
docs/PROGRESS.md     what is done, what is next, where to resume
docs/DECISIONS.md    why Blood Browser does not render the PNG, and other calls
.github/workflows/   tick, keepalive
```

## Local development

```bash
uv sync --extra dev
cp .env.example .env          # paste your Neon DATABASE_URL
uv run newsroom migrate
uv run newsroom enqueue noop --dedupe-key dev-smoke
uv run newsroom tick --limit 5 -v
uv run pytest
```

`newsroom tick` is the whole production loop; running it by hand is exactly
what CI does.

## Editing the produced content

Nothing reaches Instagram without an explicit approval row. `publish_enabled`
in the `settings` table is `false` and stays that way until a human flips it.

## Deployment

GitHub Actions secrets: `DATABASE_URL`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`,
`GROQ_API_KEY`. That is the entire production configuration.
