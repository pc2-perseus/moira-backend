-- migrate:up
CREATE TABLE researchunit_new
(
    id         INTEGER NOT NULL PRIMARY KEY,
    name       VARCHAR NOT NULL,
    short_code VARCHAR NOT NULL,
    nbs_id     INTEGER NOT NULL REFERENCES nbs (id),
    parent_id  INTEGER REFERENCES orgunit (id)
);
INSERT INTO researchunit_new SELECT * FROM researchunit;

-- Copy links before replacing the referenced table, also with foreign_keys enabled.
CREATE TABLE researchunittobetreiberstandort_new
(
    research_unit_id     INTEGER NOT NULL REFERENCES researchunit_new (id),
    betreiberstandort_id INTEGER NOT NULL REFERENCES betreiberstandort (id),
    cid                 VARCHAR NOT NULL,
    PRIMARY KEY (research_unit_id, betreiberstandort_id)
);
INSERT INTO researchunittobetreiberstandort_new SELECT * FROM researchunittobetreiberstandort;
DROP TABLE researchunittobetreiberstandort;
DROP TABLE researchunit;
ALTER TABLE researchunit_new RENAME TO researchunit;
ALTER TABLE researchunittobetreiberstandort_new RENAME TO researchunittobetreiberstandort;

-- migrate:down
CREATE TABLE researchunit_new
(
    id         INTEGER NOT NULL PRIMARY KEY,
    name       VARCHAR NOT NULL,
    short_code VARCHAR NOT NULL,
    nbs_id     INTEGER NOT NULL REFERENCES nbs (id),
    parent_id  INTEGER NOT NULL REFERENCES orgunit (id)
);
-- Fails before replacing any tables if root research units still exist.
INSERT INTO researchunit_new SELECT * FROM researchunit;

CREATE TABLE researchunittobetreiberstandort_new
(
    research_unit_id     INTEGER NOT NULL REFERENCES researchunit_new (id),
    betreiberstandort_id INTEGER NOT NULL REFERENCES betreiberstandort (id),
    cid                 VARCHAR NOT NULL,
    PRIMARY KEY (research_unit_id, betreiberstandort_id)
);
INSERT INTO researchunittobetreiberstandort_new SELECT * FROM researchunittobetreiberstandort;
DROP TABLE researchunittobetreiberstandort;
DROP TABLE researchunit;
ALTER TABLE researchunit_new RENAME TO researchunit;
ALTER TABLE researchunittobetreiberstandort_new RENAME TO researchunittobetreiberstandort;
