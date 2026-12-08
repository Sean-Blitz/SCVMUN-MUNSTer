-- Adds the consent statement shown above the signature on a waiver form.
--
-- Safe to run more than once: IF NOT EXISTS, and the default means existing rows read as an
-- empty statement (the signer view hides the block when it is empty).
ALTER TABLE waiver_forms
  ADD COLUMN IF NOT EXISTS agreement VARCHAR(2000) NOT NULL DEFAULT '';
