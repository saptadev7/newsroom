-- Retention: prune old operational rows so tables don't grow forever.
-- Core data (stories, drafts, reports, publications) is kept indefinitely.

-- Jobs older than 7 days that are done or dead are only useful for debugging.
-- Newer dead jobs help diagnose recent failures; older ones are noise.
DELETE FROM jobs
WHERE status IN ('done', 'dead')
  AND updated_at < now() - interval '7 days';

-- Agent run logs older than 90 days: useful for cost auditing, not operations.
DELETE FROM agent_runs
WHERE finished_at < now() - interval '90 days';

-- Agent Reach usage older than 30 days: daily cap is reset daily, old usage is noise.
DELETE FROM agent_reach_usage
WHERE created_at < now() - interval '30 days';
