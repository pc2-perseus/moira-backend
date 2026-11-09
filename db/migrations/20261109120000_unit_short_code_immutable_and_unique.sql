-- migrate:up
-- Fails if duplicate short codes already exist within an NBS.
CREATE UNIQUE INDEX orgunit_nbs_short_code ON orgunit (nbs_id, short_code);
CREATE UNIQUE INDEX researchunit_nbs_short_code ON researchunit (nbs_id, short_code);

-- The short code is also unique across both tables within an NBS.
CREATE TRIGGER orgunit_short_code_unique_in_researchunit BEFORE INSERT ON orgunit
WHEN EXISTS (SELECT 1 FROM researchunit WHERE nbs_id = NEW.nbs_id AND short_code = NEW.short_code)
BEGIN
    SELECT RAISE(ABORT, 'orgunit.short_code already used in this NBS');
END;
CREATE TRIGGER researchunit_short_code_unique_in_orgunit BEFORE INSERT ON researchunit
WHEN EXISTS (SELECT 1 FROM orgunit WHERE nbs_id = NEW.nbs_id AND short_code = NEW.short_code)
BEGIN
    SELECT RAISE(ABORT, 'researchunit.short_code already used in this NBS');
END;

-- The short code can no longer change, so the format check on update is obsolete.
DROP TRIGGER orgunit_short_code_update;
DROP TRIGGER researchunit_short_code_update;
CREATE TRIGGER orgunit_short_code_immutable BEFORE UPDATE OF short_code ON orgunit
WHEN NEW.short_code IS NOT OLD.short_code
BEGIN
    SELECT RAISE(ABORT, 'orgunit.short_code cannot be changed');
END;
CREATE TRIGGER researchunit_short_code_immutable BEFORE UPDATE OF short_code ON researchunit
WHEN NEW.short_code IS NOT OLD.short_code
BEGIN
    SELECT RAISE(ABORT, 'researchunit.short_code cannot be changed');
END;

-- migrate:down
DROP TRIGGER orgunit_short_code_immutable;
DROP TRIGGER researchunit_short_code_immutable;
CREATE TRIGGER orgunit_short_code_update BEFORE UPDATE OF short_code ON orgunit
WHEN length(NEW.short_code) NOT BETWEEN 1 AND 10 OR NEW.short_code GLOB '*[^a-z]*'
BEGIN
    SELECT RAISE(ABORT, 'orgunit.short_code must be 1-10 characters of a-z');
END;
CREATE TRIGGER researchunit_short_code_update BEFORE UPDATE OF short_code ON researchunit
WHEN length(NEW.short_code) NOT BETWEEN 1 AND 10 OR NEW.short_code GLOB '*[^a-z]*'
BEGIN
    SELECT RAISE(ABORT, 'researchunit.short_code must be 1-10 characters of a-z');
END;

DROP TRIGGER orgunit_short_code_unique_in_researchunit;
DROP TRIGGER researchunit_short_code_unique_in_orgunit;
DROP INDEX orgunit_nbs_short_code;
DROP INDEX researchunit_nbs_short_code;
