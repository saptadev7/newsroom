-- Core schema for the newsroom.
-- Postgres 15+. Deliberately free of extensions so it applies anywhere;
-- pgvector arrives in 0002 so a missing extension can never block Phase 1.

CREATE TABLE IF NOT EXISTS heartbeat (
    worker     text PRIMARY KEY,
    last_seen  timestamptz NOT NULL DEFAULT now(),
    note       text NOT NULL DEFAULT ''
);

-- The queue. No broker: a job is a row, and claiming is an atomic UPDATE.
CREATE TABLE IF NOT EXISTS jobs (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind          text NOT NULL,
    dedupe_key    text UNIQUE,
    payload       jsonb NOT NULL DEFAULT '{}'::jsonb,
    status        text NOT NULL DEFAULT 'pending'
                  CHECK (status IN ('pending', 'running', 'done', 'dead')),
    priority      integer NOT NULL DEFAULT 100,
    attempts      integer NOT NULL DEFAULT 0,
    max_attempts  integer NOT NULL DEFAULT 4,
    run_after     timestamptz NOT NULL DEFAULT now(),
    locked_by     text,
    locked_at     timestamptz,
    last_error    text,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS jobs_due_idx ON jobs (status, run_after) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS jobs_kind_idx ON jobs (kind, status);

CREATE TABLE IF NOT EXISTS sources (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name             text NOT NULL,
    url              text NOT NULL UNIQUE,
    kind             text NOT NULL DEFAULT 'rss'
                     CHECK (kind IN ('rss', 'atom', 'sitemap', 'gdelt', 'html', 'api')),
    category         text,
    language         text NOT NULL DEFAULT 'en',
    reliability      text NOT NULL DEFAULT 'unknown'
                     CHECK (reliability IN ('high', 'medium', 'low', 'unknown')),
    interval_minutes integer NOT NULL DEFAULT 15,
    active           boolean NOT NULL DEFAULT true,
    next_check_at    timestamptz NOT NULL DEFAULT now(),
    last_ok_at       timestamptz,
    last_error_at    timestamptz,
    last_error       text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS sources_due_idx ON sources (active, next_check_at);

CREATE TABLE IF NOT EXISTS stories (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    canonical_url  text NOT NULL,
    url_hash       text NOT NULL UNIQUE,
    title          text NOT NULL,
    title_hash     text NOT NULL,
    fingerprint    text NOT NULL,
    source_id      uuid REFERENCES sources (id) ON DELETE SET NULL,
    published_at   timestamptz,
    discovered_at  timestamptz NOT NULL DEFAULT now(),
    status         text NOT NULL DEFAULT 'discovered' CHECK (status IN (
        'discovered', 'research_pending', 'researching', 'verification_pending',
        'verified', 'verification_failed', 'analysis_pending', 'writing_pending',
        'draft_generated', 'editorial_review', 'revision_required', 'design_pending',
        'image_generated', 'quality_check_failed', 'awaiting_approval', 'approved',
        'publishing', 'published', 'publication_failed', 'rejected', 'archived'
    )),
    category       text,
    priority       integer NOT NULL DEFAULT 0,
    merged_into    uuid REFERENCES stories (id) ON DELETE SET NULL,
    updated_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS stories_status_idx ON stories (status, discovered_at DESC);
CREATE INDEX IF NOT EXISTS stories_title_hash_idx ON stories (title_hash);
CREATE INDEX IF NOT EXISTS stories_discovered_idx ON stories (discovered_at DESC);

CREATE TABLE IF NOT EXISTS story_updates (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    story_id    uuid NOT NULL REFERENCES stories (id) ON DELETE CASCADE,
    headline    text NOT NULL,
    url         text NOT NULL,
    published_at timestamptz,
    note        text,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS story_updates_story_idx ON story_updates (story_id, created_at DESC);

CREATE TABLE IF NOT EXISTS research_reports (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    story_id         uuid NOT NULL UNIQUE REFERENCES stories (id) ON DELETE CASCADE,
    summary_bengali  text,
    summary_english  text,
    confirmed_facts  jsonb NOT NULL DEFAULT '[]'::jsonb,
    reported_claims  jsonb NOT NULL DEFAULT '[]'::jsonb,
    allegations      jsonb NOT NULL DEFAULT '[]'::jsonb,
    official_statements jsonb NOT NULL DEFAULT '[]'::jsonb,
    unverified       jsonb NOT NULL DEFAULT '[]'::jsonb,
    conflicts        jsonb NOT NULL DEFAULT '[]'::jsonb,
    unknown          jsonb NOT NULL DEFAULT '[]'::jsonb,
    timeline         jsonb NOT NULL DEFAULT '[]'::jsonb,
    provider         text,
    model            text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS research_sources (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    story_id       uuid NOT NULL REFERENCES stories (id) ON DELETE CASCADE,
    url            text NOT NULL,
    canonical_url  text NOT NULL,
    title          text,
    publisher      text,
    kind           text NOT NULL DEFAULT 'news'
                   CHECK (kind IN ('primary', 'news', 'official', 'document', 'social', 'other')),
    published_at   timestamptz,
    retrieved_at   timestamptz NOT NULL DEFAULT now(),
    content_hash   text,
    -- Same original report republished is NOT independent confirmation.
    syndicated_from uuid REFERENCES research_sources (id) ON DELETE SET NULL,
    reliability    text NOT NULL DEFAULT 'unknown',
    UNIQUE (story_id, canonical_url)
);

CREATE TABLE IF NOT EXISTS verification_claims (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    story_id    uuid NOT NULL REFERENCES stories (id) ON DELETE CASCADE,
    claim       text NOT NULL,
    claim_type  text NOT NULL DEFAULT 'fact'
                CHECK (claim_type IN ('fact', 'allegation', 'quote', 'figure', 'date', 'opinion')),
    status      text NOT NULL DEFAULT 'unconfirmed'
                CHECK (status IN ('supported', 'unconfirmed', 'contradicted', 'opinion')),
    confidence  numeric(3, 2),
    evidence    jsonb NOT NULL DEFAULT '[]'::jsonb,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS claims_story_idx ON verification_claims (story_id, status);

CREATE TABLE IF NOT EXISTS content_drafts (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    story_id    uuid NOT NULL REFERENCES stories (id) ON DELETE CASCADE,
    version     integer NOT NULL DEFAULT 1,
    kind        text NOT NULL DEFAULT 'straight'
                CHECK (kind IN ('straight', 'analysis', 'commentary', 'opinion')),
    headline    text NOT NULL,
    dek         text,
    body_paragraphs jsonb NOT NULL DEFAULT '[]'::jsonb,
    sources     jsonb NOT NULL DEFAULT '[]'::jsonb,
    char_count  integer NOT NULL DEFAULT 0,
    provider    text,
    model       text,
    status      text NOT NULL DEFAULT 'draft'
                CHECK (status IN ('draft', 'in_review', 'revision_required',
                                  'approved', 'rejected')),
    created_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (story_id, version)
);

CREATE TABLE IF NOT EXISTS editorial_reviews (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    draft_id   uuid NOT NULL REFERENCES content_drafts (id) ON DELETE CASCADE,
    verdict    text NOT NULL CHECK (verdict IN ('approved', 'needs_revision', 'rejected')),
    feedback   jsonb NOT NULL DEFAULT '[]'::jsonb,
    checks     jsonb NOT NULL DEFAULT '{}'::jsonb,
    provider   text,
    model      text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS generated_images (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    draft_id      uuid NOT NULL REFERENCES content_drafts (id) ON DELETE CASCADE,
    page_no       integer NOT NULL DEFAULT 1,
    attempt       integer NOT NULL DEFAULT 1,
    path          text NOT NULL,
    public_url    text,
    width         integer NOT NULL DEFAULT 1080,
    height        integer NOT NULL DEFAULT 1350,
    font_scale    numeric(4, 3),
    render_report jsonb NOT NULL DEFAULT '{}'::jsonb,
    status        text NOT NULL DEFAULT 'generated'
                  CHECK (status IN ('generated', 'passed', 'failed')),
    created_at    timestamptz NOT NULL DEFAULT now(),
    UNIQUE (draft_id, page_no, attempt)
);

CREATE TABLE IF NOT EXISTS approvals (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    story_id    uuid NOT NULL REFERENCES stories (id) ON DELETE CASCADE,
    draft_id    uuid REFERENCES content_drafts (id) ON DELETE SET NULL,
    decision    text NOT NULL CHECK (decision IN ('approved', 'rejected')),
    decided_by  text NOT NULL,
    note        text,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS publications (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    story_id     uuid NOT NULL REFERENCES stories (id) ON DELETE CASCADE,
    draft_id     uuid NOT NULL REFERENCES content_drafts (id) ON DELETE CASCADE,
    image_id     uuid REFERENCES generated_images (id) ON DELETE SET NULL,
    provider     text NOT NULL DEFAULT 'instagram',
    media_id     text,
    permalink    text,
    status       text NOT NULL DEFAULT 'queued'
                 CHECK (status IN ('queued', 'publishing', 'published', 'failed')),
    error        text,
    published_at timestamptz,
    created_at   timestamptz NOT NULL DEFAULT now(),
    -- One draft can only ever be published once, whatever retries happen.
    UNIQUE (draft_id)
);

CREATE TABLE IF NOT EXISTS agent_runs (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    agent       text NOT NULL,
    story_id    uuid REFERENCES stories (id) ON DELETE SET NULL,
    job_id      uuid REFERENCES jobs (id) ON DELETE SET NULL,
    provider    text,
    model       text,
    status      text NOT NULL DEFAULT 'running'
                CHECK (status IN ('running', 'ok', 'failed', 'skipped')),
    tokens_in   integer,
    tokens_out  integer,
    cost_usd    numeric(10, 6),
    latency_ms  integer,
    error       text,
    started_at  timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);
CREATE INDEX IF NOT EXISTS agent_runs_agent_idx ON agent_runs (agent, started_at DESC);

CREATE TABLE IF NOT EXISTS settings (
    key        text PRIMARY KEY,
    value      jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO settings (key, value) VALUES
    ('publish_enabled', 'false'::jsonb),
    ('editorial_profile', '{"priorities": ["indian_politics", "west_bengal", "hindu_civilisational", "religious_freedom", "international_india", "bangladesh_hindus", "geopolitics", "public_policy", "history_culture"]}'::jsonb),
    ('design', '{"width": 1080, "height": 1350, "background": "#ffffff", "headline_color": "#c00000", "body_color": "#111111"}'::jsonb)
ON CONFLICT (key) DO NOTHING;

CREATE OR REPLACE FUNCTION touch_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['sources', 'stories', 'research_reports']
    LOOP
        EXECUTE format(
            'DROP TRIGGER IF EXISTS %I_touch ON %I', t, t
        );
        EXECUTE format(
            'CREATE TRIGGER %I_touch BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION touch_updated_at()', t, t
        );
    END LOOP;
END;
$$;
