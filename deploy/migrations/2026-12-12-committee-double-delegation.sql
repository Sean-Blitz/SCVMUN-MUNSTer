-- Adds the per-committee "double delegation" setting.
--
-- Existing committees are single delegations, so the column defaults to FALSE and every
-- current row keeps reading as it did. Safe to run more than once: IF NOT EXISTS, and the
-- default means an existing row needs no backfill.
ALTER TABLE committees
  ADD COLUMN IF NOT EXISTS double_delegation BOOLEAN NOT NULL DEFAULT FALSE;
