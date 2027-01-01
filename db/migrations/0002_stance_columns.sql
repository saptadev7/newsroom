-- Add relevance scoring columns to stories (Hindu watcher filter).
ALTER TABLE stories ADD COLUMN IF NOT EXISTS relevance_score numeric(3, 2) NOT NULL DEFAULT 0;
ALTER TABLE stories ADD COLUMN IF NOT EXISTS stance_matches text NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS stories_relevance_idx ON stories (relevance_score DESC, discovered_at DESC);
