-- Adds the Event Program's editable content document and uploaded-image metadata.
--
-- Safe to run more than once and on a live database: the tables are created only when
-- absent and no existing table is altered. The default document is served (and can be
-- saved) by the API until the first Admin -> Event Program save inserts row id = 1.
CREATE TABLE IF NOT EXISTS program_content (
  id INTEGER PRIMARY KEY,
  content JSONB NOT NULL DEFAULT '{}'::jsonb,
  updated_at TIMESTAMP,
  updated_by VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS program_images (
  id SERIAL PRIMARY KEY,
  file_name VARCHAR(300) NOT NULL,
  original_name VARCHAR(300) NOT NULL,
  content_type VARCHAR(100) NOT NULL,
  size_bytes INTEGER NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
