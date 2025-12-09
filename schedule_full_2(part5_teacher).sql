-- =========================================================
-- TEACHERS + ASSIGNMENTS + TIMETABLE (idempotent, Postgres)
-- Requires: auth_user, school_classes, subjects already exist
-- =========================================================

-- -- 0) (Optional) Transaction wrapper
-- BEGIN;

-- 1) TEACHERS master
CREATE TABLE IF NOT EXISTS teachers (
  id           SERIAL PRIMARY KEY,
  user_id      INT UNIQUE NOT NULL REFERENCES auth_user(id) ON DELETE CASCADE,
  full_name    VARCHAR(120) NOT NULL,
  email        VARCHAR(190) UNIQUE NOT NULL,
  phone        VARCHAR(30),
  is_active    BOOLEAN NOT NULL DEFAULT TRUE,
  created_at   TIMESTAMP NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_teachers_email ON teachers(email);

-- 2) Many-to-many: which class+subject each teacher teaches
CREATE TABLE IF NOT EXISTS teaching_assignments (
  id               SERIAL PRIMARY KEY,
  teacher_id       INT NOT NULL REFERENCES teachers(id)       ON DELETE CASCADE,
  school_class_id  INT NOT NULL REFERENCES school_classes(id) ON DELETE RESTRICT,
  subject_id       INT NOT NULL REFERENCES subjects(id)       ON DELETE RESTRICT,
  UNIQUE (teacher_id, school_class_id, subject_id)
);
CREATE INDEX IF NOT EXISTS idx_ta_teacher ON teaching_assignments(teacher_id);
CREATE INDEX IF NOT EXISTS idx_ta_class_subject ON teaching_assignments(school_class_id, subject_id);

-- 3) Timetable (weekday repeating), NO rooms per your request
--    weekday: 0=Sun ... 6=Sat
CREATE TABLE IF NOT EXISTS class_periods (
  id               SERIAL PRIMARY KEY,
  teacher_id       INT NOT NULL REFERENCES teachers(id)       ON DELETE CASCADE,
  school_class_id  INT NOT NULL REFERENCES school_classes(id) ON DELETE RESTRICT,
  subject_id       INT NOT NULL REFERENCES subjects(id)       ON DELETE RESTRICT,
  weekday          SMALLINT NOT NULL CHECK (weekday BETWEEN 0 AND 6),
  start_time       TIME NOT NULL,
  end_time         TIME NOT NULL,
  -- No room column
  UNIQUE (teacher_id, school_class_id, subject_id, weekday, start_time)
);
CREATE INDEX IF NOT EXISTS idx_cp_teacher_weekday ON class_periods(teacher_id, weekday, start_time);

-- 4) Upsert two auth_user records with working Django password hashes
--    Ms. Sarah --> email: sarah@school.edu / password: 1234
--    Mr. Arjun --> email: arjun@school.edu / password: 12345
--    (Django will accept these pbkdf2_sha256 strings.)

-- Ms. Sarah
INSERT INTO auth_user (username, email, password, is_staff, is_active, is_superuser, date_joined)
SELECT 'sarah@school.edu',
       'sarah@school.edu',
       'pbkdf2_sha256$390000$sarahsalt$Y5bLIp4lTWl7ybuzWPemun4gTh/LFq1czeZfq6zWHyM=',
       TRUE, TRUE, FALSE, NOW()
WHERE NOT EXISTS (SELECT 1 FROM auth_user WHERE email='sarah@school.edu');

-- Mr. Arjun
INSERT INTO auth_user (username, email, password, is_staff, is_active, is_superuser, date_joined)
SELECT 'arjun@school.edu',
       'arjun@school.edu',
       'pbkdf2_sha256$390000$arjunsalt$Lldguu9XkiMXrIA6JIDtlD4lzzikxIIJL4PxpCpTaKg=',
       TRUE, TRUE, FALSE, NOW()
WHERE NOT EXISTS (SELECT 1 FROM auth_user WHERE email='arjun@school.edu');

-- 5) Upsert teachers table from auth_user
INSERT INTO teachers (user_id, full_name, email)
SELECT u.id, 'Ms. Sarah', u.email
FROM auth_user u
LEFT JOIN teachers t ON t.user_id = u.id
WHERE u.email='sarah@school.edu' AND t.id IS NULL;

INSERT INTO teachers (user_id, full_name, email)
SELECT u.id, 'Mr. Arjun', u.email
FROM auth_user u
LEFT JOIN teachers t ON t.user_id = u.id
WHERE u.email='arjun@school.edu' AND t.id IS NULL;

-- 6) Resolve IDs and insert teaching assignments + daily schedule

DO $$
DECLARE
  t_sarah   INT;
  t_arjun   INT;

  c11       INT;
  c12       INT;

  sub_phy_11 INT;
  sub_phy_12 INT;
  sub_mat_11 INT;
  sub_mat_12 INT;

  d SMALLINT;
BEGIN
  -- Teachers
  SELECT id INTO t_sarah FROM teachers WHERE email='sarah@school.edu';
  SELECT id INTO t_arjun FROM teachers WHERE email='arjun@school.edu';

  -- Classes
  SELECT id INTO c11 FROM school_classes WHERE code='11' LIMIT 1;
  SELECT id INTO c12 FROM school_classes WHERE code='12' LIMIT 1;

  -- Subjects per class (exact names must match your DB)
  SELECT id INTO sub_phy_11 FROM subjects WHERE school_class_id=c11 AND name='Physics'     LIMIT 1;
  SELECT id INTO sub_phy_12 FROM subjects WHERE school_class_id=c12 AND name='Physics'     LIMIT 1;
  SELECT id INTO sub_mat_11 FROM subjects WHERE school_class_id=c11 AND name='Mathematics' LIMIT 1;
  SELECT id INTO sub_mat_12 FROM subjects WHERE school_class_id=c12 AND name='Mathematics' LIMIT 1;

  -- ---------- Teaching assignments ----------
  -- Ms. Sarah: Physics 11 & 12
  IF t_sarah IS NOT NULL AND c11 IS NOT NULL AND sub_phy_11 IS NOT NULL THEN
    INSERT INTO teaching_assignments (teacher_id, school_class_id, subject_id)
    VALUES (t_sarah, c11, sub_phy_11) ON CONFLICT DO NOTHING;
  END IF;

  IF t_sarah IS NOT NULL AND c12 IS NOT NULL AND sub_phy_12 IS NOT NULL THEN
    INSERT INTO teaching_assignments (teacher_id, school_class_id, subject_id)
    VALUES (t_sarah, c12, sub_phy_12) ON CONFLICT DO NOTHING;
  END IF;

  -- Mr. Arjun: Math 11 & 12
  IF t_arjun IS NOT NULL AND c11 IS NOT NULL AND sub_mat_11 IS NOT NULL THEN
    INSERT INTO teaching_assignments (teacher_id, school_class_id, subject_id)
    VALUES (t_arjun, c11, sub_mat_11) ON CONFLICT DO NOTHING;
  END IF;

  IF t_arjun IS NOT NULL AND c12 IS NOT NULL AND sub_mat_12 IS NOT NULL THEN
    INSERT INTO teaching_assignments (teacher_id, school_class_id, subject_id)
    VALUES (t_arjun, c12, sub_mat_12) ON CONFLICT DO NOTHING;
  END IF;

  -- ---------- Daily repeating timetable (Mon–Fri = 1..5) ----------
  -- Ms. Sarah: Physics 11 at 10:00–10:50, Physics 12 at 12:00–12:50
  IF t_sarah IS NOT NULL THEN
    FOR d IN 1..5 LOOP
      IF c11 IS NOT NULL AND sub_phy_11 IS NOT NULL THEN
        INSERT INTO class_periods(teacher_id, school_class_id, subject_id, weekday, start_time, end_time)
        VALUES (t_sarah, c11, sub_phy_11, d, TIME '10:00', TIME '10:50')
        ON CONFLICT DO NOTHING;
      END IF;

      IF c12 IS NOT NULL AND sub_phy_12 IS NOT NULL THEN
        INSERT INTO class_periods(teacher_id, school_class_id, subject_id, weekday, start_time, end_time)
        VALUES (t_sarah, c12, sub_phy_12, d, TIME '12:00', TIME '12:50')
        ON CONFLICT DO NOTHING;
      END IF;
    END LOOP;
  END IF;

  -- Mr. Arjun: Math 11 at 09:00–09:50, Math 12 at 11:00–11:50
  IF t_arjun IS NOT NULL THEN
    FOR d IN 1..5 LOOP
      IF c11 IS NOT NULL AND sub_mat_11 IS NOT NULL THEN
        INSERT INTO class_periods(teacher_id, school_class_id, subject_id, weekday, start_time, end_time)
        VALUES (t_arjun, c11, sub_mat_11, d, TIME '09:00', TIME '09:50')
        ON CONFLICT DO NOTHING;
      END IF;

      IF c12 IS NOT NULL AND sub_mat_12 IS NOT NULL THEN
        INSERT INTO class_periods(teacher_id, school_class_id, subject_id, weekday, start_time, end_time)
        VALUES (t_arjun, c12, sub_mat_12, d, TIME '11:00', TIME '11:50')
        ON CONFLICT DO NOTHING;
      END IF;
    END LOOP;
  END IF;
END $$;

COMMIT;
