ALTER TABLE courses
  ADD COLUMN IF NOT EXISTS course_type VARCHAR(32) DEFAULT 'standard';

ALTER TABLE lecture_artifacts
  ADD COLUMN IF NOT EXISTS business_english_json JSONB,
  ADD COLUMN IF NOT EXISTS translation_pairs JSONB;
