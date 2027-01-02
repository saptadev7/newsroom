-- Track per-source fetch health so a dead feed stops consuming research
-- retries instead of poisoning every tick that touches it.

ALTER TABLE sources ADD COLUMN IF NOT EXISTS consecutive_failures integer NOT NULL DEFAULT 0;

-- A source that fails to fetch three times in a row is taken out of rotation.
-- It can be re-enabled by hand (or by a weekly health check) once the site is
-- back online.
