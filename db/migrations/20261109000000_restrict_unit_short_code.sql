-- migrate:up
-- SQLite cannot add a CHECK constraint to an existing table without recreating it
-- (and all tables referencing it), so triggers enforce the format on new writes.
-- Existing rows are left untouched.
CREATE TRIGGER orgunit_short_code_insert BEFORE INSERT ON orgunit
WHEN length(NEW.short_code) NOT BETWEEN 1 AND 10 OR NEW.short_code GLOB '*[^a-z]*'
BEGIN
    SELECT RAISE(ABORT, 'orgunit.short_code must be 1-10 characters of a-z');
END;
CREATE TRIGGER orgunit_short_code_update BEFORE UPDATE OF short_code ON orgunit
WHEN length(NEW.short_code) NOT BETWEEN 1 AND 10 OR NEW.short_code GLOB '*[^a-z]*'
BEGIN
    SELECT RAISE(ABORT, 'orgunit.short_code must be 1-10 characters of a-z');
END;
CREATE TRIGGER researchunit_short_code_insert BEFORE INSERT ON researchunit
WHEN length(NEW.short_code) NOT BETWEEN 1 AND 10 OR NEW.short_code GLOB '*[^a-z]*'
BEGIN
    SELECT RAISE(ABORT, 'researchunit.short_code must be 1-10 characters of a-z');
END;
CREATE TRIGGER researchunit_short_code_update BEFORE UPDATE OF short_code ON researchunit
WHEN length(NEW.short_code) NOT BETWEEN 1 AND 10 OR NEW.short_code GLOB '*[^a-z]*'
BEGIN
    SELECT RAISE(ABORT, 'researchunit.short_code must be 1-10 characters of a-z');
END;

-- migrate:down
DROP TRIGGER orgunit_short_code_insert;
DROP TRIGGER orgunit_short_code_update;
DROP TRIGGER researchunit_short_code_insert;
DROP TRIGGER researchunit_short_code_update;
