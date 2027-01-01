-- Every Agent Reach call costs money, so each one is a row. The daily cap is
-- counted from this table; the dashboard and a human can both audit it.
CREATE TABLE IF NOT EXISTS agent_reach_usage (
    id         bigserial PRIMARY KEY,
    kind       text        NOT NULL,              -- 'read' | 'search'
    target     text        NOT NULL,
    ok         boolean     NOT NULL DEFAULT false,
    error      text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_agent_reach_usage_created
    ON agent_reach_usage (created_at DESC);
