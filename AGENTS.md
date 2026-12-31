# Working agreement

- `newsroom tick` is the only entry point production uses. If a feature cannot
  run inside a tick (claim → work → commit → exit), it does not belong in the
  pipeline.
- State lives in Postgres. Never in memory, never in a file, never in a
  workflow artefact.
- Every handler must be idempotent: it may be retried after a crash at any
  point, and it may run twice for the same payload.
- Never publish without an `approvals` row. `publish_enabled` defaults to false.
- Never invent a source URL, a quote or a number. Unverifiable claims are
  `unconfirmed`, and `contradicted` blocks the story.
- Pure logic (normalisation, scoring, extraction) gets a unit test; anything
  touching the network or the database gets exercised through `tick`.
- `docs/PROGRESS.md` is updated before ending a session, or the next session
  starts blind.
