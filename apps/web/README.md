# newsroom-web (Phase 1 app)

Local development:

    npm run dev

Needs `DATABASE_URL`, `SESSION_SECRET`, `ADMIN_PASSWORD` in
`apps/web/.env.local` (see `D:\\newsroom\\scripts\\make_credentials.py`).

Production build and deploy (run from `apps/web`):

    npx opennextjs-cloudflare build
    npx wrangler secret put DATABASE_URL
    npx wrangler secret put SESSION_SECRET
    npx wrangler secret put ADMIN_PASSWORD
    npx opennextjs-cloudflare deploy

`SESSION_SECRET` is the same 32+ char random value used locally; in
production generate a new one (do not reuse the local one).
