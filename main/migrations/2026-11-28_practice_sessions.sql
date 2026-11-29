-- Applied by main/src/shared/deploy.py (`npm run migrate`). Added 2026-11-28.

CREATE TABLE IF NOT EXISTS "practice_sessions" (
    id BIGSERIAL PRIMARY KEY,

    user_id BIGINT NOT NULL,

    -- Deleting a page also deletes its history.
    page_id BIGINT NOT NULL REFERENCES pages (id) ON DELETE CASCADE,

    started_at TIMESTAMP WITH TIME ZONE NOT NULL,

    -- Updated while the session runs.
    last_active_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- Visible time only; hidden-tab time is not counted.
    duration_seconds INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_practice_sessions_user_page ON practice_sessions (user_id, page_id);

COMMENT ON TABLE practice_sessions IS 'One row per practice visit of a page (written only after 60 visible seconds).';
