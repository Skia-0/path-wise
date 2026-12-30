-- Run once in the Supabase SQL editor BEFORE deploying the code that uses it.
-- Safe to run again.
BEGIN;

-- adaptive: the original practice session. mock: timed paper. retry: questions answered wrongly before.
ALTER TABLE practice_sessions ADD COLUMN IF NOT EXISTS mode text NOT NULL DEFAULT 'adaptive';

CREATE TABLE IF NOT EXISTS bookmarks (
    user_id     uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    question_id uuid NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, question_id)
);

-- Only the backend (service role) reads or writes this table, so RLS is on with no policies.
ALTER TABLE bookmarks ENABLE ROW LEVEL SECURITY;

COMMIT;
