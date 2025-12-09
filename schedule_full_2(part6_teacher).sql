-- ========= QUIZ SESSIONS: allow multiple per schedule (system + teacher) =========
BEGIN;

-- 1) Add a type label; default 'system' for existing rows (system-generated).
ALTER TABLE quiz_sessions
  ADD COLUMN IF NOT EXISTS session_type VARCHAR(20) NOT NULL DEFAULT 'system';

-- 2) Drop any UNIQUE constraint on (schedule_id) regardless of its name.
DO $$
DECLARE
  conname text;
BEGIN
  SELECT pc.conname
  INTO conname
  FROM pg_constraint pc
  JOIN pg_class c ON c.oid = pc.conrelid
  WHERE c.relname = 'quiz_sessions'
    AND pc.contype = 'u'
    AND pg_get_constraintdef(pc.oid) ILIKE '%UNIQUE% (schedule_id%';

  IF conname IS NOT NULL THEN
    EXECUTE format('ALTER TABLE quiz_sessions DROP CONSTRAINT %I', conname);
  END IF;
END $$;

-- 3) Add composite uniqueness to avoid exact duplicates (guarded).
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM pg_constraint pc
    JOIN pg_class c ON c.oid = pc.conrelid
    WHERE c.relname = 'quiz_sessions'
      AND pc.contype = 'u'
      AND pc.conname = 'quiz_sessions_unique_label'
  ) THEN
    ALTER TABLE quiz_sessions
      ADD CONSTRAINT quiz_sessions_unique_label
      UNIQUE (school_class_id, subject_id, topic_id, date, session_type, title);
  END IF;
END $$;

-- 4) Helpful index for lookups (idempotent).
CREATE INDEX IF NOT EXISTS idx_quiz_sessions_class_subject_date_type
  ON quiz_sessions (school_class_id, subject_id, date, session_type);

-- 5) (Optional) Retag any past teacher-made sessions if needed:
-- UPDATE quiz_sessions
--   SET session_type='teacher'
--   WHERE session_type='system' AND title ILIKE '%Teacher Quiz%';

COMMIT;
