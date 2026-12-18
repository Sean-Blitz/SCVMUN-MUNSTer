-- Adds the buttons shown at the very top of the login screen.
--
-- Safe to run more than once and on a live database: the table is created only if absent,
-- and the seeded "Main Website" button is inserted only when no row with that label exists.
-- Its URL is just the initial destination; an admin edits it in Admin -> Displays.
CREATE TABLE IF NOT EXISTS login_links (
  id SERIAL PRIMARY KEY,
  label VARCHAR(80) NOT NULL,
  url VARCHAR(300) NOT NULL,
  position INTEGER NOT NULL DEFAULT 0
);

INSERT INTO login_links (label, url, position)
SELECT 'Main Website', 'https://scvmun.com', 0
WHERE NOT EXISTS (SELECT 1 FROM login_links WHERE label = 'Main Website');
