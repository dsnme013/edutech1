-- -- ========= Assignments master =========
-- CREATE TABLE IF NOT EXISTS assignments (
--   id SERIAL PRIMARY KEY,
--   school_class_id INT NOT NULL REFERENCES school_classes(id) ON DELETE RESTRICT,
--   subject_id      INT NOT NULL REFERENCES subjects(id)      ON DELETE RESTRICT,
--   chapter_id      INT NOT NULL REFERENCES chapters(id)      ON DELETE CASCADE,
--   title           VARCHAR(255) NOT NULL,
--   unlock_date     DATE NOT NULL,                  -- unlocks the day after chapter completes
--   due_date        DATE NOT NULL,                  -- window to complete
--   status          VARCHAR(20) NOT NULL DEFAULT 'published',  -- published|archived|draft
--   created_at      TIMESTAMP NOT NULL DEFAULT NOW(),
--   UNIQUE (school_class_id, subject_id, chapter_id, unlock_date)
-- );

-- CREATE INDEX IF NOT EXISTS idx_assignments_dates
--   ON assignments (unlock_date, due_date);

-- CREATE INDEX IF NOT EXISTS idx_assignments_cls_subj
--   ON assignments (school_class_id, subject_id);

-- -- ========= Assignment questions =========
-- CREATE TABLE IF NOT EXISTS assignment_questions (
--   id SERIAL PRIMARY KEY,
--   assignment_id INT NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
--   sort_order    INT NOT NULL,
--   question_text TEXT NOT NULL,
--   max_points    NUMERIC(6,2) DEFAULT NULL,
--   UNIQUE (assignment_id, sort_order)
-- );

-- -- ========= Student submission (one per student per assignment) =========
-- CREATE TABLE IF NOT EXISTS assignment_submissions (
--   id SERIAL PRIMARY KEY,
--   assignment_id INT NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
--   student_id    INT NOT NULL REFERENCES students(id)   ON DELETE CASCADE,
--   submitted_at  TIMESTAMP,                     -- set when student finalizes or auto after last answer
--   status        VARCHAR(20) NOT NULL DEFAULT 'in_progress',  -- in_progress|submitted|graded
--   total_score   NUMERIC(8,2) DEFAULT NULL,
--   UNIQUE (assignment_id, student_id)
-- );

-- CREATE INDEX IF NOT EXISTS idx_asub_assignment
--   ON assignment_submissions (assignment_id, student_id);

-- -- ========= Per-question answers with OCR + LLM =========
-- CREATE TABLE IF NOT EXISTS assignment_answers (
--   id SERIAL PRIMARY KEY,
--   submission_id  INT NOT NULL REFERENCES assignment_submissions(id) ON DELETE CASCADE,
--   question_id    INT NOT NULL REFERENCES assignment_questions(id)   ON DELETE CASCADE,
--   file_path      TEXT,                           -- Django FileField path if you store it here (optional)
--   extracted_text TEXT,
--   feedback       TEXT,
--   is_correct     BOOLEAN,                        -- optional if your LLM decides
--   score          NUMERIC(6,2),
--   created_at     TIMESTAMP NOT NULL DEFAULT NOW(),
--   UNIQUE (submission_id, question_id)
-- );

-- -- Helpful composite index for latest answers lookup patterns
-- CREATE INDEX IF NOT EXISTS idx_ans_submission_question_created
--   ON assignment_answers (submission_id, question_id, created_at DESC);


-- -- =====================================================================
-- -- INSERT: Class 12 · Physics · "Electric Charges and Fields"
-- -- Chapter last date: 2025-10-10
-- -- unlock_date = 2025-10-11 ; due_date = 2025-10-14  (3-day window; change if needed)
-- -- Add 10 questions.
-- -- =====================================================================
-- DO $$
-- DECLARE
--   v_class_id     INT;
--   v_subject_id   INT;
--   v_chapter_id   INT;
--   v_assignment_id INT;

--   v_unlock_date  DATE := DATE '2025-10-11';   -- day after 2025-10-10
--   v_due_date     DATE := DATE '2025-10-14';   -- 3 days after unlock (adjust as you like)
-- BEGIN
--   -- Resolve Class 12
--   SELECT id INTO v_class_id
--   FROM school_classes
--   WHERE code = '12'
--   LIMIT 1;

--   IF v_class_id IS NULL THEN
--     RAISE EXCEPTION 'No school_class found for code %', '12';
--   END IF;

--   -- Resolve Subject: Physics (for Class 12)
--   SELECT s.id INTO v_subject_id
--   FROM subjects s
--   WHERE s.school_class_id = v_class_id
--     AND s.name = 'Physics'
--   LIMIT 1;

--   IF v_subject_id IS NULL THEN
--     RAISE EXCEPTION 'No subject % for class_code %', 'Physics', '12';
--   END IF;

--   -- Resolve Chapter: Electric Charges and Fields
--   SELECT c.id INTO v_chapter_id
--   FROM chapters c
--   WHERE c.school_class_id = v_class_id
--     AND c.subject_id      = v_subject_id
--     AND c.name            = 'Electric Charges and Fields'
--   LIMIT 1;

--   IF v_chapter_id IS NULL THEN
--     RAISE EXCEPTION 'No chapter named % for class_code % / subject %',
--       'Electric Charges and Fields', '12', 'Physics';
--   END IF;

--   -- Create (or upsert) the assignment
--   INSERT INTO assignments (
--       school_class_id, subject_id, chapter_id,
--       title, unlock_date, due_date, status
--   )
--   VALUES (
--       v_class_id, v_subject_id, v_chapter_id,
--       'Assignment – Electric Charges and Fields',
--       v_unlock_date, v_due_date, 'published'
--   )
--   ON CONFLICT (school_class_id, subject_id, chapter_id, unlock_date)
--   DO UPDATE SET
--       title = EXCLUDED.title,
--       due_date = EXCLUDED.due_date,
--       status = EXCLUDED.status
--   RETURNING id INTO v_assignment_id;

--   -- Insert 10 questions (idempotent on (assignment_id, sort_order))
--   WITH q (sort_order, question_text) AS (
--     VALUES
--       (1,  'State and explain Coulomb’s law. Define absolute permittivity and relative permittivity, and mention their SI units.'),
--       (2,  'Differentiate conductors and insulators with examples. Describe the process of charging by induction with a neat labelled diagram.'),
--       (3,  'State the principle of superposition for electrostatic forces and fields. Explain its significance with a short example.'),
--       (4,  'Define electric field. Derive the expression for the electric field due to a point charge and describe properties of electric field lines.'),
--       (5,  'Define an electric dipole and dipole moment. Derive the electric field on the axial and equatorial line of a dipole (magnitude and direction).'),
--       (6,  'Obtain the expression for torque on an electric dipole placed in a uniform electric field. Hence write the potential energy U = −p·E and discuss stable vs. unstable equilibrium.'),
--       (7,  'State Gauss’s law. Write the conditions under which Gauss’s law simplifies calculations. Give two examples of suitable Gaussian surfaces.'),
--       (8,  'Using Gauss’s law, derive the electric field due to an infinitely long, straight, uniformly charged wire. Write the final expression and the direction of the field.'),
--       (9,  'Using Gauss’s law, derive the electric field near an infinite, uniformly charged plane sheet. Comment on the field’s dependence on distance.'),
--       (10, 'Explain electric field inside and outside a uniformly charged spherical shell using Gauss’s law.')
--   )
--   INSERT INTO assignment_questions (assignment_id, sort_order, question_text, max_points)
--   SELECT v_assignment_id, q.sort_order, q.question_text, NULL
--   FROM q
--   ON CONFLICT (assignment_id, sort_order) DO NOTHING;

--   RAISE NOTICE 'Assignment ready. id=%, unlock=%, due=%', v_assignment_id, v_unlock_date, v_due_date;
-- END $$;


-- =============================================================================================================================
-- ===========================================================================================================================================
-- -- ===========================
-- -- FRESH INSTALL (clean slate)
-- -- ===========================
-- -- Drop in dependency-safe order
-- DROP VIEW  IF EXISTS student_assignments_status CASCADE;
-- DROP VIEW  IF EXISTS assignments_with_dates CASCADE;

-- DROP TABLE IF EXISTS assignment_answers        CASCADE;
-- DROP TABLE IF EXISTS assignment_submissions    CASCADE;
-- DROP TABLE IF EXISTS assignment_questions      CASCADE;
-- DROP TABLE IF EXISTS assignments               CASCADE;








-- ====================================
-- 1) Master table: assignments (dynamic)
-- ====================================
CREATE TABLE IF NOT EXISTS assignments (
  id                  SERIAL PRIMARY KEY,
  school_class_id     INT NOT NULL REFERENCES school_classes(id) ON DELETE RESTRICT,
  subject_id          INT NOT NULL REFERENCES subjects(id)      ON DELETE RESTRICT,
  chapter_id          INT NOT NULL REFERENCES chapters(id)      ON DELETE CASCADE,

  title               VARCHAR(255) NOT NULL,

  -- Dynamic date configuration
  window_days         INT NOT NULL DEFAULT 3,       -- due = unlock + window_days
  override_unlock_date DATE,                        -- optional admin override
  override_due_date    DATE,                        -- optional admin override

  status              VARCHAR(20) NOT NULL DEFAULT 'published',  -- draft|published|archived
  created_at          TIMESTAMP NOT NULL DEFAULT NOW(),
  updated_at          TIMESTAMP NOT NULL DEFAULT NOW(),

  -- one assignment per chapter per class/subject
  UNIQUE (school_class_id, subject_id, chapter_id)
);

CREATE INDEX IF NOT EXISTS idx_assignments_cls_subj_chapter
  ON assignments (school_class_id, subject_id, chapter_id);

-- Touch updated_at on update
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
  NEW.updated_at := NOW();
  RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_assignments_touch ON assignments;
CREATE TRIGGER trg_assignments_touch
BEFORE UPDATE ON assignments
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

-- =========================================
-- 2) Questions, Submissions, Per-question answers
-- =========================================
CREATE TABLE IF NOT EXISTS assignment_questions (
  id            SERIAL PRIMARY KEY,
  assignment_id INT NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
  sort_order    INT NOT NULL,
  question_text TEXT NOT NULL,
  max_points    NUMERIC(6,2),
  UNIQUE (assignment_id, sort_order)
);
CREATE INDEX IF NOT EXISTS idx_aq_assignment
  ON assignment_questions (assignment_id, sort_order);

CREATE TABLE IF NOT EXISTS assignment_submissions (
  id            SERIAL PRIMARY KEY,
  assignment_id INT NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
  student_id    INT NOT NULL REFERENCES students(id)   ON DELETE CASCADE,
  submitted_at  TIMESTAMP,
  status        VARCHAR(20) NOT NULL DEFAULT 'in_progress',  -- in_progress|submitted|graded
  total_score   NUMERIC(8,2),
  UNIQUE (assignment_id, student_id)
);
CREATE INDEX IF NOT EXISTS idx_asub_assignment
  ON assignment_submissions (assignment_id, student_id);

CREATE TABLE IF NOT EXISTS assignment_answers (
  id             SERIAL PRIMARY KEY,
  submission_id  INT NOT NULL REFERENCES assignment_submissions(id) ON DELETE CASCADE,
  question_id    INT NOT NULL REFERENCES assignment_questions(id)   ON DELETE CASCADE,
  file_path      TEXT,
  extracted_text TEXT,
  feedback       TEXT,
  is_correct     BOOLEAN,
  score          NUMERIC(6,2),
  created_at     TIMESTAMP NOT NULL DEFAULT NOW(),
  UNIQUE (submission_id, question_id)
);
CREATE INDEX IF NOT EXISTS idx_ans_submission_question_created
  ON assignment_answers (submission_id, question_id, created_at DESC);

-- ============================================================
-- 3) VIEW: assignments_with_dates (dynamic unlock/due resolver)
-- ============================================================
CREATE OR REPLACE VIEW assignments_with_dates AS
WITH base AS (
  SELECT
    a.*,
    (
      SELECT MAX(t.scheduled_date)::date
      FROM topics t
      WHERE t.chapter_id = a.chapter_id
    ) AS chapter_last_date
  FROM assignments a
)
SELECT
  b.*,
  COALESCE(
    b.override_unlock_date,
    CASE WHEN b.chapter_last_date IS NOT NULL
         THEN (b.chapter_last_date + INTERVAL '1 day')::date
         ELSE NULL
    END
  ) AS effective_unlock_date,
  COALESCE(
    b.override_due_date,
    CASE WHEN b.chapter_last_date IS NOT NULL
         THEN ( (b.chapter_last_date + INTERVAL '1 day')
              + (b.window_days::int) * INTERVAL '1 day')::date
         ELSE NULL
    END
  ) AS effective_due_date
FROM base b;

-- =================================================================
-- 4) VIEW: student_assignments_status (per-student visibility/state)
-- =================================================================
CREATE OR REPLACE VIEW student_assignments_status AS
SELECT
  s.id                  AS student_id,
  s.school_class_id     AS school_class_id,
  awd.id                AS assignment_id,
  awd.subject_id,
  awd.chapter_id,
  awd.title,
  awd.effective_unlock_date,
  awd.effective_due_date,
  (CURRENT_DATE >= awd.effective_unlock_date) AS is_unlocked,
  (CURRENT_DATE >= awd.effective_unlock_date AND CURRENT_DATE <= awd.effective_due_date) AS is_open,
  (asub.id IS NOT NULL AND asub.status IN ('submitted','graded')) AS is_submitted,
  asub.status AS submission_status,
  asub.submitted_at,
  asub.total_score
FROM students s
JOIN assignments_with_dates awd
  ON awd.school_class_id = s.school_class_id
LEFT JOIN assignment_submissions asub
  ON asub.assignment_id = awd.id
 AND asub.student_id    = s.id;

-- ====================================================================================
-- 5) Helper function: upsert assignment for a chapter (idempotent)
-- ====================================================================================
CREATE OR REPLACE FUNCTION upsert_assignment_for_chapter(
  p_class_code   TEXT,
  p_subject_name TEXT,
  p_chapter_name TEXT,
  p_title        TEXT,
  p_window_days  INT DEFAULT 3
) RETURNS INT LANGUAGE plpgsql AS $$
DECLARE
  v_class_id      INT;
  v_subject_id    INT;
  v_chapter_id    INT;
  v_assignment_id INT;
BEGIN
  SELECT id INTO v_class_id
  FROM school_classes
  WHERE code = p_class_code
  LIMIT 1;
  IF v_class_id IS NULL THEN
    RAISE EXCEPTION 'No school_class found for code %', p_class_code;
  END IF;

  SELECT s.id INTO v_subject_id
  FROM subjects s
  WHERE s.school_class_id = v_class_id
    AND s.name = p_subject_name
  LIMIT 1;
  IF v_subject_id IS NULL THEN
    RAISE EXCEPTION 'No subject % for class_code %', p_subject_name, p_class_code;
  END IF;

  SELECT c.id INTO v_chapter_id
  FROM chapters c
  WHERE c.school_class_id = v_class_id
    AND c.subject_id      = v_subject_id
    AND c.name            = p_chapter_name
  LIMIT 1;
  IF v_chapter_id IS NULL THEN
    RAISE EXCEPTION 'No chapter % for class_code % / subject %', p_chapter_name, p_class_code, p_subject_name;
  END IF;

  INSERT INTO assignments (school_class_id, subject_id, chapter_id, title, window_days, status)
  VALUES (v_class_id, v_subject_id, v_chapter_id, p_title, COALESCE(p_window_days, 3), 'published')
  ON CONFLICT (school_class_id, subject_id, chapter_id)
  DO UPDATE SET title = EXCLUDED.title,
                window_days = EXCLUDED.window_days,
                status = EXCLUDED.status
  RETURNING id INTO v_assignment_id;

  RETURN v_assignment_id;
END $$;

-- ====================================================================================
-- 6) Helper: fetch effective dates for one assignment
-- ====================================================================================
CREATE OR REPLACE FUNCTION get_assignment_dates(p_assignment_id INT)
RETURNS TABLE(unlock_date DATE, due_date DATE)
LANGUAGE sql AS $$
  SELECT awd.effective_unlock_date, awd.effective_due_date
  FROM assignments_with_dates awd
  WHERE awd.id = p_assignment_id
$$;

-- ====================================================================================
-- 7) Seed: Class 12 / Physics / "Electric Charges and Fields" + 10 questions
--    (Dates resolve dynamically from topics.max(scheduled_date) + 1)
-- ====================================================================================
DO $$
DECLARE
  v_assignment_id INT;
BEGIN
  v_assignment_id := upsert_assignment_for_chapter(
    p_class_code   => '12',
    p_subject_name => 'Physics',
    p_chapter_name => 'Electric Charges and Fields',
    p_title        => 'Assignment — Electric Charges and Fields',
    p_window_days  => 3
  );

  WITH q(sort_order, question_text) AS (
    VALUES
      (1,  'State and explain Coulomb’s law. Define absolute and relative permittivity with SI units.'),
      (2,  'Differentiate conductors and insulators with examples. Explain charging by induction with a neat diagram.'),
      (3,  'State the superposition principle for electrostatic forces/fields and illustrate with a short example.'),
      (4,  'Define electric field. Derive E due to a point charge and list properties of electric field lines.'),
      (5,  'Define an electric dipole and dipole moment. Derive the field on axial and equatorial lines.'),
      (6,  'Derive the torque on an electric dipole in a uniform electric field. Write U = −p·E and discuss stable/unstable equilibrium.'),
      (7,  'State Gauss’s law. When does it simplify field calculations? Give two examples of Gaussian surfaces.'),
      (8,  'Using Gauss’s law, derive the electric field due to an infinitely long uniformly charged wire.'),
      (9,  'Using Gauss’s law, derive the field near an infinite uniformly charged plane sheet; comment on distance dependence.'),
      (10, 'Explain electric field inside and outside a uniformly charged spherical shell using Gauss’s law.')
  )
  INSERT INTO assignment_questions (assignment_id, sort_order, question_text, max_points)
  SELECT v_assignment_id, sort_order, question_text, NULL
  FROM q
  ON CONFLICT (assignment_id, sort_order) DO NOTHING;

  RAISE NOTICE 'Assignment % ready (see assignments_with_dates for dynamic dates).', v_assignment_id;
END $$;

-- =========================
-- 8) Quick sanity checks
-- =========================
-- A) Verify assignment exists
-- SELECT * FROM assignments WHERE title ILIKE 'Assignment — Electric Charges and Fields';

-- B) See dynamic dates (will be NULL until topics exist for that chapter)
-- SELECT id, title, effective_unlock_date, effective_due_date
-- FROM assignments_with_dates
-- ORDER BY id DESC
-- LIMIT 10;

-- C) For a given student (replace 123)
-- SELECT * FROM student_assignments_status WHERE student_id = 123 ORDER BY effective_unlock_date DESC;

-- SELECT c.id AS chapter_id, c.name,
--        MAX(t.scheduled_date) AS last_topic_date
-- FROM chapters c
-- LEFT JOIN topics t ON t.chapter_id = c.id
-- WHERE c.name = 'Electric Charges and Fields'
-- GROUP BY c.id, c.name;


-- SELECT id, title, effective_unlock_date, effective_due_date, window_days
-- FROM assignments_with_dates
-- WHERE title ILIKE '%Electric Charges and Fields%';


-- SELECT * FROM assignments_with_dates LIMIT 5

