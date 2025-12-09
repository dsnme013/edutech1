-- Ensure school_classes table exists
CREATE TABLE IF NOT EXISTS school_classes (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    code VARCHAR(20) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE
);

-- Subjects table
CREATE TABLE IF NOT EXISTS subjects (
    id SERIAL PRIMARY KEY,
    school_class_id INT REFERENCES school_classes(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    short_name VARCHAR(50),
    sort_order INT DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE
);


-- Chapters table
CREATE TABLE IF NOT EXISTS chapters (
    id SERIAL PRIMARY KEY,
    school_class_id INT REFERENCES school_classes(id) ON DELETE CASCADE,
    subject_id INT REFERENCES subjects(id) ON DELETE SET NULL,
    name VARCHAR(255) NOT NULL,
    teaching_days INT NOT NULL,
    practice_days INT NOT NULL,
    test_days INT NOT NULL,
    slug VARCHAR(160),
    template_path VARCHAR(255),
    is_active BOOLEAN DEFAULT TRUE
);

-- -- Drop existing global unique constraint
-- ALTER TABLE chapters DROP CONSTRAINT IF EXISTS chapters_slug_key;

-- Add unique constraint per class
ALTER TABLE chapters
ADD CONSTRAINT chapters_slug_class_unique UNIQUE (school_class_id, slug);


-- Add slug column
ALTER TABLE chapters ADD COLUMN IF NOT EXISTS slug varchar(160);

-- Fill slug if missing
UPDATE chapters
SET slug = regexp_replace(lower(name), '[^a-z0-9]+', '-', 'g')
WHERE slug IS NULL OR slug = '';

-- Ensure slug is not null
ALTER TABLE chapters ALTER COLUMN slug SET NOT NULL;

-- Add unique constraint (manually check if not exists)
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.table_constraints
    WHERE constraint_name = 'chapters_slug_key'
      AND table_name = 'chapters'
  ) THEN
    ALTER TABLE chapters ADD CONSTRAINT chapters_slug_key UNIQUE (slug);
  END IF;
END $$;

-- Add template_path column
ALTER TABLE chapters ADD COLUMN IF NOT EXISTS template_path varchar(255);

-- Update template_path based on class, subject, and chapter
UPDATE chapters c
SET template_path =
    'topics/chapters/'
    || regexp_replace(lower(sc.name), '[^a-z0-9]+', '_', 'g')  -- class folder
    || '/'
    || regexp_replace(lower(s.name), '[^a-z0-9]+', '_', 'g')   -- subject folder
    || '/'
    || c.slug                                                  -- chapter folder
    || '/'
    || c.slug || '.html'                                       -- HTML file inside chapter folder
FROM school_classes sc, subjects s
WHERE c.school_class_id = sc.id
  AND c.subject_id = s.id
  AND (c.template_path IS NULL OR c.template_path = '');

-- Make sure template_path is not null
ALTER TABLE chapters ALTER COLUMN template_path SET NOT NULL;

-- Add is_active column
ALTER TABLE chapters ADD COLUMN IF NOT EXISTS is_active boolean NOT NULL DEFAULT true;

-- Trigger function to auto-fill slug & template_path
CREATE OR REPLACE FUNCTION set_chapter_fields() RETURNS trigger AS $$
BEGIN
  IF NEW.slug IS NULL OR NEW.slug = '' THEN
    NEW.slug := regexp_replace(lower(NEW.name), '[^a-z0-9]+', '-', 'g');
  END IF;

  IF NEW.template_path IS NULL OR NEW.template_path = '' THEN
    NEW.template_path :=
      'topics/chapters/'
      || regexp_replace(lower((SELECT sc.name FROM school_classes sc WHERE sc.id = NEW.school_class_id)), '[^a-z0-9]+', '_', 'g')
      || '/'
      || regexp_replace(lower((SELECT s.name FROM subjects s WHERE s.id = NEW.subject_id)), '[^a-z0-9]+', '_', 'g')
      || '/'
      || NEW.slug
      || '/'
      || NEW.slug || '.html';
  END IF;

  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create trigger
DROP TRIGGER IF EXISTS trg_chapters_autofill ON chapters;
CREATE TRIGGER trg_chapters_autofill
BEFORE INSERT OR UPDATE ON chapters
FOR EACH ROW
EXECUTE FUNCTION set_chapter_fields();


-- Drop existing global unique constraint
ALTER TABLE chapters DROP CONSTRAINT IF EXISTS chapters_slug_key;


-- Topics table
CREATE TABLE IF NOT EXISTS topics (
    id SERIAL PRIMARY KEY,
    school_class_id INT REFERENCES school_classes(id) ON DELETE CASCADE,
    chapter_id INT REFERENCES chapters(id) ON DELETE SET NULL,
    subject_id INT REFERENCES subjects(id) ON DELETE SET NULL,
    title VARCHAR(255) NOT NULL,
    class_type VARCHAR(50) NOT NULL,
    day INT NOT NULL,
    scheduled_date DATE,
    html_id VARCHAR(100),
    deleted_at TIMESTAMP NULL
);


-- Schedule table
CREATE TABLE IF NOT EXISTS schedule (
    id SERIAL PRIMARY KEY,
    school_class_id INT REFERENCES school_classes(id) ON DELETE CASCADE,
    topic_id INT REFERENCES topics(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    is_holiday BOOLEAN DEFAULT FALSE
);

ALTER TABLE schedule
ADD CONSTRAINT unique_schedule_per_class_topic_date
UNIQUE (school_class_id, topic_id, date);

-- Holidays table
CREATE TABLE IF NOT EXISTS holidays (
    id SERIAL PRIMARY KEY,
    school_class_id INT REFERENCES school_classes(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    date DATE NOT NULL
);


INSERT INTO school_classes (name, code) VALUES
('Class 11','11'),
('Class 12','12');


-- Class 11
INSERT INTO subjects (school_class_id, name, short_name, sort_order)
VALUES
(1,'English','Eng',10),
(1,'Mathematics','Math',20),
(1,'Physics','Phys',30),
(1,'Chemistry','Chem',40);

-- Class 12
INSERT INTO subjects (school_class_id, name, short_name, sort_order)
VALUES
(2,'English','Eng',10),
(2,'Mathematics','Math',20),
(2,'Physics','Phys',30),
(2,'Chemistry','Chem',40);



-- Class 11
INSERT INTO holidays (school_class_id, name, date) VALUES
(1,'New Year Day','2025-01-01'),
(1,'Bhogi','2025-01-13'),
(1,'Sankranti/Pongal','2025-01-14'),
(1,'Republic Day','2025-01-26'),
(1,'Maha Shivaratri','2025-02-26'),
(1,'Holi','2025-03-14'),
(1,'Ugadi','2025-03-30'),
(1,'Eid Ul Fitr (Ramzan)','2025-03-31'),
(1,'Following Day Of Ramzan','2025-04-01'),
(1,'Babu Jagjivan Ram’s Birthday','2025-04-05'),
(1,'Shri Ram Navami','2025-04-06'),
(1,'Dr.B.R. Ambedkar’S Birthday','2025-04-14'),
(1,'Good Friday','2025-04-18'),
(1,'Eid- ul- Azha (Bakrid)','2025-06-07'),
(1,'Muharram or Ashoora','2025-07-06'),
(1,'Bonalu','2025-07-21'),
(1,'Raksha Bandhan 2Day','2025-08-09'),
(1,'Independence Day','2025-08-15'),
(1,'Sri Krishna Astami','2025-08-16'),
(1,'Vinayaka Chavithi','2025-08-27'),
(1,'Eid Miladun Nabi','2025-09-05'),
(1,'Bathukamma Starting Day','2025-09-21'),
(1,'Mahatma Gandhi Jayanthi/Dasara','2025-10-02'),
(1,'Following Day Of Dasara','2025-10-03'),
(1,'Diwali or Deepavali','2025-10-20'),
(1,'Kartika Purnima/ Guru Nanak’s Birthday','2025-11-05'),
(1,'Christmas','2025-12-25'),
(1,'Following Day Of Christmas','2025-12-26');

-- Class 12
INSERT INTO holidays (school_class_id, name, date) SELECT 2, name, date FROM holidays WHERE school_class_id=1;



--Class 11 Maths chapters
INSERT INTO chapters (school_class_id, subject_id, name, teaching_days, practice_days, test_days)
VALUES
(1, 2, 'Sets', 15, 5, 1),
(1, 2, 'Relations and Functions', 12, 4, 1),
(1, 2, 'Trigonometric Functions', 10, 3, 1),
(1, 2, 'Complex Numbers and Quadratic Equations', 12, 4, 1),
(1, 2, 'Linear Inequalities', 8, 3, 1),
(1, 2, 'Permutations and Combinations', 6, 2, 1),
(1, 2, 'Binomial Theorem', 5, 2, 1),
(1, 2, 'Sequences and Series', 10, 3, 1),
(1, 2, 'Straight Lines', 8, 3, 1),
(1, 2, 'Conic Sections', 12, 4, 1),
(1, 2, 'Introduction to Three Dimensional Geometry', 6, 2, 1),
(1, 2, 'Limits and Derivatives', 10, 3, 1),
(1, 2, 'Statistics', 6, 2, 1),
(1, 2, 'Probability', 6, 2, 1);


--Class 12 Maths chapters
INSERT INTO chapters (school_class_id, subject_id, name, teaching_days, practice_days, test_days)
VALUES
(2, 6, 'Relations and Functions', 15, 5, 1),
(2, 6, 'Inverse Trignometric Functions', 12, 4, 1),
(2, 6, 'Matrices', 10, 3, 1),
(2, 6, 'Determinants', 12, 4, 1),
(2, 6, 'Continuity and Differentiability', 8, 3, 1);


-- Class 12 Physics Chapters
INSERT INTO chapters (school_class_id, subject_id, name, teaching_days, practice_days, test_days)
VALUES
(2, 7, 'Electric Charges and Fields', 15, 5, 1),
(2, 7, 'Electrostatic Potential and Capacitance', 12, 4, 1),
(2, 7, 'Current Electricity', 10, 3, 1),
(2, 7, 'Moving Charges and Magnetism', 12, 4, 1),
(2, 7, 'Magnetism and Matter', 8, 3, 1),
(2, 7, 'Electromagnetic Induction', 10, 3, 1),
(2, 7, 'Alternating Current', 10, 3, 1),
(2, 7, 'Electromagnetic Waves', 8, 2, 1),
(2, 7, 'Ray Optics and Optical Instruments', 12, 4, 1),
(2, 7, 'Wave Optics', 10, 3, 1),
(2, 7, 'Dual Nature of Radiation and Matter', 8, 3, 1),
(2, 7, 'Atoms', 7, 2, 1),
(2, 7, 'Nuclei', 7, 2, 1),
(2, 7, 'Semiconductor Electronics: Materials, Devices and Simple Circuits', 12, 4, 1);


-- Chapter 1: SETS (chapter_id = 1)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 1, 2, 'Introduction', 'class', 1, '2025-10-01', 'intro'),
(1, 1, 2, 'Sets and their Representations', 'class', 2, '2025-10-04', 'repr'),
(1, 1, 2, 'The Empty Set', 'class', 3, '2025-10-06', 'empty'),
(1, 1, 2, 'Finite and Infinite Sets', 'class', 4, '2025-10-07', 'finite'),
(1, 1, 2, 'Equal Sets', 'class', 5, '2025-10-08', 'equal'),
(1, 1, 2, 'Subsets', 'class', 6, '2025-10-09', 'subsets'),
(1, 1, 2, 'Universal Set', 'class', 7, '2025-10-10', 'universal'),
(1, 1, 2, 'Venn Diagrams', 'class', 8, '2025-10-11', 'venn'),
(1, 1, 2, 'Operations on Sets', 'class', 9, '2025-10-13', 'operations'),
(1, 1, 2, 'Complement of a Set', 'class', 10, '2025-10-14', 'complement');

-- Chapter 2: RELATIONS AND FUNCTIONS (chapter_id = 2)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 2, 2, 'Introduction', 'class', 1, '2025-10-15', 'intro'),
(1, 2, 2, 'Cartesian Products of Sets', 'class', 2, '2025-10-16', 'cartesian'),
(1, 2, 2, 'Relations', 'class', 3, '2025-10-17', 'relations'),
(1, 2, 2, 'Functions', 'class', 4, '2025-10-18', 'functions');

-- Chapter 3: TRIGONOMETRIC FUNCTIONS (chapter_id = 3)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 3, 2, 'Introduction', 'class', 1, '2025-06-30', 'intro'),
(1, 3, 2, 'Angles', 'class', 2, '2025-07-01', 'angles'),
(1, 3, 2, 'Trigonometric Functions', 'class', 3, '2025-07-02', 'trig_functions'),
(1, 3, 2, 'Trigonometric Functions of Sum and Difference of Two Angles', 'class', 4, '2025-07-03', 'trig_sum_diff');

-- Chapter 4: COMPLEX NUMBERS AND QUADRATIC EQUATIONS (chapter_id = 4)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 4, 2, 'Introduction', 'class', 1, '2025-07-04', 'intro'),
(1, 4, 2, 'Complex Numbers', 'class', 2, '2025-07-05', 'complex_numbers'),
(1, 4, 2, 'Algebra of Complex Numbers', 'class', 3, '2025-07-07', 'algebra'),
(1, 4, 2, 'The Modulus and the Conjugate of a Complex Number', 'class', 4, '2025-07-08', 'modulus_conjugate'),
(1, 4, 2, 'Argand Plane and Polar Representation', 'class', 5, '2025-07-09', 'argand_polar');

-- Chapter 5: LINEAR INEQUALITIES (chapter_id = 5)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 5, 2, 'Introduction', 'class', 1, '2025-07-10', 'intro'),
(1, 5, 2, 'Inequalities', 'class', 2, '2025-07-11', 'inequalities'),
(1, 5, 2, 'Algebraic Solutions of Linear Inequalities in One Variable and their Graphical Representation', 'class', 3, '2025-07-12', 'algebra_graphical');

-- Chapter 6: PERMUTATIONS AND COMBINATIONS (chapter_id = 6)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 6, 2, 'Introduction', 'class', 1, '2025-07-14', 'intro'),
(1, 6, 2, 'Fundamental Principle of Counting', 'class', 2, '2025-07-15', 'fundamental_counting'),
(1, 6, 2, 'Permutations', 'class', 3, '2025-07-16', 'permutations');

-- Chapter 7: BINOMIAL THEOREM (chapter_id = 7)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 7, 2, 'Introduction', 'class', 1, '2025-07-17', 'intro'),
(1, 7, 2, 'Binomial Theorem for Positive Integral Indices', 'class', 2, '2025-07-18', 'binomial_theorem');

-- Chapter 8: SEQUENCES AND SERIES (chapter_id = 8)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 8, 2, 'Introduction', 'class', 1, '2025-07-19', 'intro'),
(1, 8, 2, 'Sequences', 'class', 2, '2025-07-20', 'sequences'),
(1, 8, 2, 'Series', 'class', 3, '2025-07-21', 'series'),
(1, 8, 2, 'Geometric Progression (G. P.)', 'class', 4, '2025-07-22', 'geometric_progression'),
(1, 8, 2, 'Relationship Between A.M. and G.M.', 'class', 5, '2025-07-23', 'am_gm');

-- Chapter 9: STRAIGHT LINES (chapter_id = 9)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 9, 2, 'Introduction', 'class', 1, '2025-07-24', 'intro'),
(1, 9, 2, 'Slope of a Line', 'class', 2, '2025-07-25', 'slope'),
(1, 9, 2, 'Various Forms of the Equation of a Line', 'class', 3, '2025-07-26', 'equation_forms');

-- Chapter 10: CONIC SECTIONS (chapter_id = 10)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 10, 2, 'Introduction', 'class', 1, '2025-07-28', 'intro'),
(1, 10, 2, 'Sections of a Cone', 'class', 2, '2025-07-29', 'sections_cone'),
(1, 10, 2, 'Circle', 'class', 3, '2025-07-30', 'circle'),
(1, 10, 2, 'Parabola', 'class', 4, '2025-07-31', 'parabola'),
(1, 10, 2, 'Ellipse', 'class', 5, '2025-08-01', 'ellipse'),
(1, 10, 2, 'Hyperbola', 'class', 6, '2025-08-02', 'hyperbola');

-- Chapter 11: INTRODUCTION TO THREE DIMENSIONAL GEOMETRY (chapter_id = 11)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 11, 2, 'Introduction', 'class', 1, '2025-08-03', 'intro'),
(1, 11, 2, 'Coordinate Axes and Coordinate Planes in Three Dimensional Space', 'class', 2, '2025-08-04', 'coordinate_planes'),
(1, 11, 2, 'Coordinates of a Point in Space', 'class', 3, '2025-08-05', 'coordinates_point'),
(1, 11, 2, 'Distance between Two Points', 'class', 4, '2025-08-06', 'distance_points');

-- Chapter 12: LIMITS AND DERIVATIVES (chapter_id = 12)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 12, 2, 'Introduction', 'class', 1, '2025-08-07', 'intro'),
(1, 12, 2, 'Intuitive Idea of Derivatives', 'class', 2, '2025-08-08', 'intuitive_derivatives'),
(1, 12, 2, 'Limits', 'class', 3, '2025-08-09', 'limits'),
(1, 12, 2, 'Limits of Trigonometric Functions', 'class', 4, '2025-08-11', 'limits_trig'),
(1, 12, 2, 'Derivatives', 'class', 5, '2025-08-12', 'derivatives');

-- Chapter 13: STATISTICS (chapter_id = 13)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 13, 2, 'Introduction', 'class', 1, '2025-08-13', 'intro'),
(1, 13, 2, 'Measures of Dispersion', 'class', 2, '2025-08-14', 'measures_dispersion'),
(1, 13, 2, 'Range', 'class', 3, '2025-08-15', 'range'),
(1, 13, 2, 'Mean Deviation', 'class', 4, '2025-08-16', 'mean_deviation'),
(1, 13, 2, 'Variance and Standard Deviation', 'class', 5, '2025-08-17', 'variance_std');

-- Chapter 14: PROBABILITY (chapter_id = 14)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(1, 14, 2, 'Event', 'class', 1, '2025-08-18', 'event'),
(1, 14, 2, 'Axiomatic Approach to Probability', 'class', 2, '2025-08-19', 'axiomatic_probability');



-- Class 12 ---Chapter 1: Relations and Functions (chapter_id = 15)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(2, 15, 6, 'Introduction', 'class', 1, '2025-10-01', 'intro'),
(2, 15, 6, 'Types of Relations', 'class', 2, '2025-10-04', 'topic1'),
(2, 15, 6, 'Types of Functions', 'class', 3, '2025-10-06', 'topic2'),
(2, 15, 6, 'Composition of Functions and Invertible Function', 'class', 4, '2025-10-07', 'topic3');


-- Class 12 ---Chapter 2: INVERSE TRIGONOMETRIC FUNCTIONS (chapter_id = 16)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(2, 16, 6, 'Introduction', 'class', 1, '2025-10-08', 'intro'),
(2, 16, 6, 'Basic Concepts', 'class', 2, '2025-10-09', 'topic1'),
(2, 16, 6, 'Properties of Inverse Trigonometric Functions', 'class', 3, '2025-10-10', 'topic2');


-- Class 12 ---Chapter 3: Matrices (chapter_id = 17)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(2, 17, 6, 'Introduction', 'class', 1, '2025-10-11', 'intro'),
(2, 17, 6, 'Matrix', 'class', 2, '2025-10-13', 'topic1'),
(2, 17, 6, 'Types of Matrices', 'class', 3, '2025-10-14', 'topic2'),
(2, 17, 6, 'Operations on Matrices', 'class', 4, '2025-10-15', 'topic3'),
(2, 17, 6, 'Transpose of a Matrix', 'class', 5, '2025-10-16', 'topic4'),
(2, 17, 6, 'Symmetric and Skew Symmetric Matrices', 'class', 6, '2025-10-17', 'topic5'),
(2, 17, 6, 'Invertible Matrices', 'class', 7, '2025-10-18', 'topic6');


-- Class 12 ---Chapter 1: Electric Charges and Fields (chapter_id = 20)
INSERT INTO topics (school_class_id, chapter_id, subject_id, title, class_type, day, scheduled_date, html_id)
VALUES
(2, 20, 7, 'Introduction', 'class', 1, '2025-10-04', 'intro'),
(2, 20, 7, 'Electric Charge', 'class', 2, '2025-10-06', 'topic1'),
(2, 20, 7, 'Solubility', 'class', 3, '2025-10-07', 'topic2'),
(2, 20, 7, 'Vapour Pressure of Liquid Solutions', 'class', 4, '2025-10-08', 'topic3'),
(2, 20, 7, 'Ideal and Nonideal Solutions', 'class', 5, '2025-10-09', 'topic4'),
(2, 20, 7, 'Colligative Properties and Determination of Molar Mass', 'class', 6, '2025-10-10', 'topic5');




select * from chapters
