-- The publisher now parks a story at 'publishing_blocked' when PUBLISH_ENABLED
-- is off, instead of failing silently. Add the status to the stories CHECK.

ALTER TABLE stories DROP CONSTRAINT IF EXISTS stories_status_check;

ALTER TABLE stories ADD CONSTRAINT stories_status_check CHECK (status IN (
    'discovered', 'research_pending', 'researching', 'verification_pending',
    'verified', 'verification_failed', 'analysis_pending', 'writing_pending',
    'draft_generated', 'editorial_review', 'revision_required', 'design_pending',
    'image_generated', 'quality_check_failed', 'awaiting_approval', 'approved',
    'publishing', 'published', 'publication_failed', 'rejected', 'archived',
    'publishing_blocked'
));
