-- Multiple signature lines per waiver form (e.g. parent + student).
--
-- Safe to run more than once. Existing rows keep working: an empty signature list reads as
-- the original single "Signature" line, and old signatures fall back to signature_name.
ALTER TABLE waiver_forms
  ADD COLUMN IF NOT EXISTS signature_slots JSONB NOT NULL DEFAULT '[]'::jsonb;

ALTER TABLE waiver_signatures
  ADD COLUMN IF NOT EXISTS signatures JSONB NOT NULL DEFAULT '[]'::jsonb;
