CREATE TABLE IF NOT EXISTS users (
  id SERIAL PRIMARY KEY,
  telegram_user_id BIGINT UNIQUE NOT NULL,
  telegram_chat_id BIGINT NOT NULL,
  username VARCHAR(255),
  first_name VARCHAR(255),
  last_name VARCHAR(255),
  current_course_id INTEGER,
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS courses (
  id SERIAL PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title VARCHAR(255) NOT NULL,
  created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS lectures (
  id SERIAL PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  number INTEGER,
  lecture_date DATE DEFAULT CURRENT_DATE,
  title VARCHAR(255),
  status VARCHAR(32) DEFAULT 'uploaded',
  error_message TEXT,
  telegram_file_id VARCHAR(255) NOT NULL,
  file_unique_id VARCHAR(255),
  file_name VARCHAR(255),
  mime_type VARCHAR(255),
  file_size INTEGER,
  duration_seconds INTEGER,
  transcript_text TEXT,
  summary_short TEXT,
  summary_full TEXT,
  tables_json TEXT,
  docx_path TEXT,
  pdf_path TEXT,
  created_at TIMESTAMP DEFAULT NOW(),
  updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS lecture_artifacts (
  id SERIAL PRIMARY KEY,
  lecture_id INTEGER NOT NULL REFERENCES lectures(id) ON DELETE CASCADE,
  artifact_type VARCHAR(32) NOT NULL,
  path TEXT,
  content_text TEXT,
  content_json TEXT,
  created_at TIMESTAMP DEFAULT NOW()
);
