-- Adds the Admin -> Event Program "Display program" switch.
--
-- Safe to run more than once. Existing saved programs default to visible (TRUE), so the
-- upgrade does not hide the page until an admin deliberately turns it off.
ALTER TABLE program_content
  ADD COLUMN IF NOT EXISTS released BOOLEAN NOT NULL DEFAULT TRUE;
