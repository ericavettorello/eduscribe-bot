ALTER TABLE lecture_artifacts
  ADD COLUMN IF NOT EXISTS transcript_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  ADD COLUMN IF NOT EXISTS transcript_en TEXT,
  ADD COLUMN IF NOT EXISTS transcript_it TEXT,
  ADD COLUMN IF NOT EXISTS summary_json JSONB NOT NULL DEFAULT '{}'::jsonb;

UPDATE lecture_artifacts
SET transcript_json = '{}'::jsonb
WHERE transcript_json IS NULL;

UPDATE lecture_artifacts
SET summary_json = '{}'::jsonb
WHERE summary_json IS NULL;
