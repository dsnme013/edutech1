-- 1.1 Quiz session per class+subject+topic+date (one per schedule row)
CREATE TABLE IF NOT EXISTS quiz_sessions (
  id SERIAL PRIMARY KEY,
  schedule_id INT NOT NULL
      REFERENCES schedule(id) ON DELETE CASCADE,
  school_class_id INT NOT NULL
      REFERENCES school_classes(id) ON DELETE RESTRICT,
  subject_id INT NOT NULL
      REFERENCES subjects(id) ON DELETE RESTRICT,
  topic_id INT NOT NULL
      REFERENCES topics(id) ON DELETE CASCADE,
  date DATE NOT NULL,
  title VARCHAR(255) NOT NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'draft', -- draft|published|archived
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  UNIQUE (schedule_id)
);

-- 1.2 Questions (5 per day as per your current plan)
CREATE TABLE IF NOT EXISTS quiz_questions (
  id SERIAL PRIMARY KEY,
  session_id INT NOT NULL
      REFERENCES quiz_sessions(id) ON DELETE CASCADE,
  text TEXT NOT NULL,
  explanation TEXT,          -- shown after submit
  sort_order INT NOT NULL,   -- 1..5
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  UNIQUE (session_id, sort_order)
);

-- 1.3 Options (at least 2; exactly one correct for MCQ single-answer)
CREATE TABLE IF NOT EXISTS quiz_options (
  id SERIAL PRIMARY KEY,
  question_id INT NOT NULL
      REFERENCES quiz_questions(id) ON DELETE CASCADE,
  text TEXT NOT NULL,
  is_correct BOOLEAN NOT NULL DEFAULT FALSE
);

-- 1.4 Helpful indexes
CREATE INDEX IF NOT EXISTS idx_quiz_sessions_date
  ON quiz_sessions (date);

CREATE INDEX IF NOT EXISTS idx_quiz_sessions_class_subject_date
  ON quiz_sessions (school_class_id, subject_id, date);

CREATE INDEX IF NOT EXISTS idx_quiz_questions_session
  ON quiz_questions (session_id, sort_order);

CREATE INDEX IF NOT EXISTS idx_quiz_options_question
  ON quiz_options (question_id);



BEGIN;

WITH
cls AS (
  SELECT id AS class_id FROM school_classes WHERE code = '11' LIMIT 1
),
sub AS (
  SELECT s.id AS subject_id
  FROM subjects s JOIN cls ON s.school_class_id = cls.class_id
  WHERE s.name = 'Mathematics'
  LIMIT 1
),
ch AS (
  SELECT c.id AS chapter_id
  FROM chapters c
  WHERE c.school_class_id = (SELECT class_id FROM cls)
    AND c.subject_id      = (SELECT subject_id FROM sub)
    AND c.name            = 'Sets'
  LIMIT 1
),
t AS (
  -- Topic that’s scheduled on 2025-10-04
  SELECT id AS topic_id, scheduled_date AS date
  FROM topics
  WHERE chapter_id = (SELECT chapter_id FROM ch)
    AND scheduled_date = DATE '2025-10-04'
  LIMIT 1
),
sch AS (
  INSERT INTO schedule (school_class_id, topic_id, date)
  SELECT (SELECT class_id FROM cls), (SELECT topic_id FROM t), (SELECT date FROM t)
  ON CONFLICT (school_class_id, topic_id, date) DO NOTHING
  RETURNING id
),
sch_final AS (
  SELECT id FROM sch
  UNION ALL
  SELECT sc.id
  FROM schedule sc
  WHERE sc.school_class_id = (SELECT class_id FROM cls)
    AND sc.topic_id        = (SELECT topic_id FROM t)
    AND sc.date            = (SELECT date FROM t)
  LIMIT 1
),
make_session AS (
  INSERT INTO quiz_sessions (schedule_id, school_class_id, subject_id, topic_id, date, title, status)
  SELECT
    (SELECT id FROM sch_final),
    (SELECT class_id FROM cls),
    (SELECT subject_id FROM sub),
    (SELECT topic_id FROM t),
    (SELECT date FROM t),
    'Pop Quiz – Sets (' || to_char((SELECT date FROM t),'YYYY-MM-DD') || ')',
    'published'
  ON CONFLICT (schedule_id) DO NOTHING
  RETURNING id
)
SELECT
  (SELECT id FROM sch_final)  AS schedule_id,
  COALESCE((SELECT id FROM make_session),
           (SELECT id FROM quiz_sessions WHERE schedule_id=(SELECT id FROM sch_final))) AS session_id;

COMMIT;


SELECT id AS session_id
FROM quiz_sessions
WHERE schedule_id = (
  SELECT sc.id
  FROM schedule sc
  JOIN school_classes c ON c.id = sc.school_class_id AND c.code = '11'
  JOIN topics t ON t.id = sc.topic_id
  WHERE t.scheduled_date = DATE '2025-10-04'
  LIMIT 1
);




ROLLBACK;




DO $$
DECLARE
  v_class_code   text := '11';
  v_subject_name text := 'Mathematics';
  v_date         date := DATE '2025-10-04';

  v_class_id     int;
  v_subject_id   int;
  v_topic_id     int;
  v_schedule_id  int;
  v_session_id   int;

  v_qid          int;
BEGIN
  -- 1) Resolve class and subject
  SELECT id INTO v_class_id
  FROM school_classes
  WHERE code = v_class_code
  LIMIT 1;

  IF v_class_id IS NULL THEN
    RAISE EXCEPTION 'No school_class found for code %', v_class_code;
  END IF;

  SELECT s.id INTO v_subject_id
  FROM subjects s
  WHERE s.school_class_id = v_class_id
    AND s.name = v_subject_name
  LIMIT 1;

  IF v_subject_id IS NULL THEN
    RAISE EXCEPTION 'No subject % for class_code %', v_subject_name, v_class_code;
  END IF;

  -- 2) Find the topic scheduled on v_date (uses topics.scheduled_date)
  SELECT t.id
  INTO v_topic_id
  FROM topics t
  WHERE t.school_class_id = v_class_id
    AND t.subject_id      = v_subject_id
    AND t.scheduled_date  = v_date
  LIMIT 1;

  IF v_topic_id IS NULL THEN
    RAISE EXCEPTION 'No topic scheduled on % for class_code % / subject %',
      v_date, v_class_code, v_subject_name;
  END IF;

  -- 3) Ensure schedule row exists for that class/topic/date
  INSERT INTO schedule (school_class_id, topic_id, date)
  VALUES (v_class_id, v_topic_id, v_date)
  ON CONFLICT (school_class_id, topic_id, date) DO NOTHING;

  SELECT id INTO v_schedule_id
  FROM schedule
  WHERE school_class_id = v_class_id
    AND topic_id        = v_topic_id
    AND date            = v_date
  LIMIT 1;

  IF v_schedule_id IS NULL THEN
    RAISE EXCEPTION 'Could not create/find schedule for %', v_date;
  END IF;

  -- 4) Ensure quiz session exists (published)
  INSERT INTO quiz_sessions (schedule_id, school_class_id, subject_id, topic_id, date, title, status)
  VALUES (
    v_schedule_id, v_class_id, v_subject_id, v_topic_id, v_date,
    'Pop Quiz – ' || v_subject_name || ' (' || to_char(v_date,'YYYY-MM-DD') || ')',
    'published'
  )
  ON CONFLICT (schedule_id) DO NOTHING;

  SELECT id INTO v_session_id
  FROM quiz_sessions
  WHERE schedule_id = v_schedule_id;

  IF v_session_id IS NULL THEN
    RAISE EXCEPTION 'Could not create/find quiz_sessions for schedule_id %', v_schedule_id;
  END IF;

  /* ------------------ Q1 ------------------ */
  INSERT INTO quiz_questions (session_id, text, explanation, sort_order)
  VALUES (
    v_session_id,
    'Which of the following is a correct roster (tabular) representation of the set of vowels in the English alphabet?',
    'Roster form lists distinct elements within curly braces. Vowels are {a, e, i, o, u}.',
    1
  )
  ON CONFLICT (session_id, sort_order) DO NOTHING
  RETURNING id INTO v_qid;

  IF v_qid IS NULL THEN
    SELECT id INTO v_qid FROM quiz_questions WHERE session_id=v_session_id AND sort_order=1;
  END IF;

  INSERT INTO quiz_options (question_id, text, is_correct) VALUES
    (v_qid, '{a, e, i, o, u}', TRUE),
    (v_qid, '{a, b, c, d, e}', FALSE),
    (v_qid, '{A, E, I, O, U, Y}', FALSE),
    (v_qid, '(a, e, i, o, u)', FALSE);

  /* ------------------ Q2 ------------------ */
  INSERT INTO quiz_questions (session_id, text, explanation, sort_order)
  VALUES (
    v_session_id,
    'Let A = {1, 2, 3, 4}. Which statement about the empty set ∅ is TRUE?',
    '∅ is a subset of every set; it has cardinality 0 and is different from {∅}.',
    2
  )
  ON CONFLICT (session_id, sort_order) DO NOTHING
  RETURNING id INTO v_qid;

  IF v_qid IS NULL THEN
    SELECT id INTO v_qid FROM quiz_questions WHERE session_id=v_session_id AND sort_order=2;
  END IF;

  INSERT INTO quiz_options (question_id, text, is_correct) VALUES
    (v_qid, '∅ ⊆ A', TRUE),
    (v_qid, '∅ = {∅}', FALSE),
    (v_qid, 'n(∅) = 1', FALSE),
    (v_qid, '∅ ∈ A', FALSE);

  /* ------------------ Q3 ------------------ */
  INSERT INTO quiz_questions (session_id, text, explanation, sort_order)
  VALUES (
    v_session_id,
    'Let U = {1,2,3,4,5,6}, A = {1,2,3}, B = {3,4,5}. What is A ∪ B?',
    'Union contains elements that are in A or B (or both).',
    3
  )
  ON CONFLICT (session_id, sort_order) DO NOTHING
  RETURNING id INTO v_qid;

  IF v_qid IS NULL THEN
    SELECT id INTO v_qid FROM quiz_questions WHERE session_id=v_session_id AND sort_order=3;
  END IF;

  INSERT INTO quiz_options (question_id, text, is_correct) VALUES
    (v_qid, '{1,2,3,4,5}', TRUE),
    (v_qid, '{3}', FALSE),
    (v_qid, '{1,2,4,6}', FALSE),
    (v_qid, '{1,2,3,5,6}', FALSE);

  /* ------------------ Q4 ------------------ */
  INSERT INTO quiz_questions (session_id, text, explanation, sort_order)
  VALUES (
    v_session_id,
    'Let U = {1,2,3,4,5,6}, A = {1,3,5}. The complement Aᶜ (with respect to U) is:',
    'Complement = U \\ A.',
    4
  )
  ON CONFLICT (session_id, sort_order) DO NOTHING
  RETURNING id INTO v_qid;

  IF v_qid IS NULL THEN
    SELECT id INTO v_qid FROM quiz_questions WHERE session_id=v_session_id AND sort_order=4;
  END IF;

  INSERT INTO quiz_options (question_id, text, is_correct) VALUES
    (v_qid, '{2,4,6}', TRUE),
    (v_qid, '{1,3,5}', FALSE),
    (v_qid, '{1,2,3,4,5,6}', FALSE),
    (v_qid, '{2,3,4,5,6}', FALSE);

  /* ------------------ Q5 ------------------ */
  INSERT INTO quiz_questions (session_id, text, explanation, sort_order)
  VALUES (
    v_session_id,
    'Which statement is TRUE about set equality?',
    'Two sets are equal iff they have exactly the same elements (order and duplicates don’t matter).',
    5
  )
  ON CONFLICT (session_id, sort_order) DO NOTHING
  RETURNING id INTO v_qid;

  IF v_qid IS NULL THEN
    SELECT id INTO v_qid FROM quiz_questions WHERE session_id=v_session_id AND sort_order=5;
  END IF;

  INSERT INTO quiz_options (question_id, text, is_correct) VALUES
    (v_qid, '{2,4,6} = {6,4,2}', TRUE),
    (v_qid, '{a,a,b} = {a,b,b}', FALSE),
    (v_qid, '{1,2} = {1,2,3}', FALSE),
    (v_qid, '{ } = {∅}', FALSE);

  RAISE NOTICE 'Quiz ready. session_id=%, date=%', v_session_id, v_date;
END $$;




-- Attempts: exactly one per (session, student)
CREATE TABLE IF NOT EXISTS quiz_attempts (
  id                SERIAL PRIMARY KEY,
  session_id        INT NOT NULL
                      REFERENCES quiz_sessions(id) ON DELETE CASCADE,
  student_id        INT NOT NULL
                      REFERENCES students(id) ON DELETE CASCADE,
  started_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  submitted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  duration_seconds  INT,
  total_questions   INT NOT NULL,
  correct_count     INT NOT NULL,
  wrong_count       INT NOT NULL,
  unanswered_count  INT NOT NULL,
  score_percent     NUMERIC(5,2) NOT NULL,
  UNIQUE (session_id, student_id)
);

CREATE INDEX IF NOT EXISTS idx_attempts_by_student ON quiz_attempts(student_id, submitted_at DESC);
CREATE INDEX IF NOT EXISTS idx_attempts_by_session ON quiz_attempts(session_id);

-- Attempt answers
CREATE TABLE IF NOT EXISTS quiz_attempt_answers (
  id               SERIAL PRIMARY KEY,
  attempt_id       INT NOT NULL
                     REFERENCES quiz_attempts(id) ON DELETE CASCADE,
  question_id      INT NOT NULL
                     REFERENCES quiz_questions(id) ON DELETE CASCADE,
  chosen_option_id INT
                     REFERENCES quiz_options(id) ON DELETE SET NULL,
  is_correct       BOOLEAN NOT NULL,
  UNIQUE (attempt_id, question_id)
);

CREATE INDEX IF NOT EXISTS idx_attempt_answers_attempt  ON quiz_attempt_answers(attempt_id);
CREATE INDEX IF NOT EXISTS idx_attempt_answers_question ON quiz_attempt_answers(question_id);




BEGIN;

-- 1) If it exists, drop the old unique and attempt_no
DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_name='quiz_attempts' AND column_name='attempt_no'
  ) THEN
    ALTER TABLE quiz_attempts DROP CONSTRAINT IF EXISTS quiz_attempts_session_student_attempt_no_key;
    ALTER TABLE quiz_attempts DROP COLUMN attempt_no;
  END IF;
END $$;

-- 2) Add the new unique constraint (one attempt per student per session)
ALTER TABLE quiz_attempts
  ADD CONSTRAINT quiz_attempts_session_student_unique
  UNIQUE (session_id, student_id);

COMMIT;
