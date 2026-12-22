-- Full-screen announcements: message, role audience, per-account acknowledgements and images.
-- Safe to run more than once. The application never seeds an announcement.
CREATE TABLE IF NOT EXISTS announcement_images (
  id SERIAL PRIMARY KEY,
  file_name VARCHAR(255) NOT NULL UNIQUE,
  content_type VARCHAR(30) NOT NULL,
  size_bytes INTEGER NOT NULL,
  alt VARCHAR(200) NOT NULL DEFAULT '',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS announcements (
  id SERIAL PRIMARY KEY,
  body_markdown VARCHAR(4000) NOT NULL,
  image_id INTEGER REFERENCES announcement_images(id) ON DELETE SET NULL,
  revision INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP,
  CONSTRAINT uq_announcements_image UNIQUE (image_id)
);

CREATE TABLE IF NOT EXISTS announcement_roles (
  announcement_id INTEGER NOT NULL REFERENCES announcements(id) ON DELETE CASCADE,
  role VARCHAR(20) NOT NULL,
  PRIMARY KEY (announcement_id, role),
  CONSTRAINT ck_announcement_roles_role CHECK (role IN ('delegate', 'advisor', 'chair')),
  CONSTRAINT uq_announcement_roles_role UNIQUE (role)
);

CREATE TABLE IF NOT EXISTS announcement_acknowledgements (
  announcement_id INTEGER NOT NULL REFERENCES announcements(id) ON DELETE CASCADE,
  account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  role VARCHAR(20) NOT NULL,
  revision INTEGER NOT NULL,
  acknowledged_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (announcement_id, account_id, role),
  CONSTRAINT ck_announcement_ack_role CHECK (role IN ('delegate', 'advisor', 'chair'))
);

CREATE INDEX IF NOT EXISTS ix_announcement_ack_account
  ON announcement_acknowledgements (account_id);
