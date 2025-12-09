-- 1) Students table (if not already created)
CREATE TABLE IF NOT EXISTS students (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE
        REFERENCES auth_user(id) ON DELETE CASCADE,
    school_class_id INTEGER NOT NULL
        REFERENCES school_classes(id) ON DELETE RESTRICT,
    full_name VARCHAR(150),
    roll_no VARCHAR(50)
);

-- 2) Seed users + students
-- User 1 (Class 11) - password: 1234
WITH u AS (
  INSERT INTO auth_user (
    password, last_login, is_superuser, username,
    first_name, last_name, email, is_staff, is_active, date_joined
  ) VALUES (
    'pbkdf2_sha256$600000$a1fZQ9sJ3H7F$2z4km0l6ZEzPI0b1J23lutONuhZFHHHC4iUPwI9lARA=',
    NULL, FALSE, 'stu11a',
    'Alice', '', 'alice11@example.com', FALSE, TRUE, NOW()
  )
  RETURNING id
)
INSERT INTO students (user_id, school_class_id, full_name, roll_no)
SELECT id, 1, 'Alice 11', '11-001' FROM u;

-- User 2 (Class 11) - password: 12345
WITH u AS (
  INSERT INTO auth_user (
    password, last_login, is_superuser, username,
    first_name, last_name, email, is_staff, is_active, date_joined
  ) VALUES (
    'pbkdf2_sha256$600000$b8KpLm92QsTz$QkNni/SZp0dbsx5511YO/Fd7pUKtRueYTj2NLTknIZY=',
    NULL, FALSE, 'stu11b',
    'Ben', '', 'ben11@example.com', FALSE, TRUE, NOW()
  )
  RETURNING id
)
INSERT INTO students (user_id, school_class_id, full_name, roll_no)
SELECT id, 1, 'Ben 11', '11-002' FROM u;

-- User 3 (Class 12) - password: 123456
WITH u AS (
  INSERT INTO auth_user (
    password, last_login, is_superuser, username,
    first_name, last_name, email, is_staff, is_active, date_joined
  ) VALUES (
    'pbkdf2_sha256$600000$c3XyZa76MnOp$hn64eA+SV9PjYBJUACCsmwU+MBkZlXG0nnULvOi3aLE=',
    NULL, FALSE, 'stu12a',
    'Cara', '', 'cara12@example.com', FALSE, TRUE, NOW()
  )
  RETURNING id
)
INSERT INTO students (user_id, school_class_id, full_name, roll_no)
SELECT id, 2, 'Cara 12', '12-001' FROM u;

-- User 4 (Class 12) - password: 123456 (same as user 3, allowed)
WITH u AS (
  INSERT INTO auth_user (
    password, last_login, is_superuser, username,
    first_name, last_name, email, is_staff, is_active, date_joined
  ) VALUES (
    'pbkdf2_sha256$600000$d5UvRt43GhIj$bDce929B6CABkE4DmiDdgc4oaf2UEQw/KlTmGzY9IQo=',
    NULL, FALSE, 'stu12b',
    'Dan', '', 'dan12@example.com', FALSE, TRUE, NOW()
  )
  RETURNING id
)
INSERT INTO students (user_id, school_class_id, full_name, roll_no)
SELECT id, 2, 'Dan 12', '12-002' FROM u;


ALTER TABLE students
ADD COLUMN IF NOT EXISTS admission_number VARCHAR(50) UNIQUE;

UPDATE students
SET admission_number = CASE
    WHEN id = 1 THEN 'A11001'
    WHEN id = 2 THEN 'A11002'
    WHEN id = 3 THEN 'A12001'
    WHEN id = 4 THEN 'A12002'
END;

select * from students