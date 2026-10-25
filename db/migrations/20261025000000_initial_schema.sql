-- migrate:up
CREATE TABLE betreiberstandort
(
    id         INTEGER NOT NULL,
    name       VARCHAR NOT NULL,
    short_code VARCHAR NOT NULL,
    id_for_cid VARCHAR NOT NULL,
    PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_betreiberstandort_id_for_cid ON betreiberstandort (id_for_cid);

CREATE TABLE nbs
(
    id         INTEGER NOT NULL,
    name       VARCHAR NOT NULL,
    short_code VARCHAR NOT NULL,
    id_for_cid VARCHAR NOT NULL,
    PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_nbs_id_for_cid ON nbs (id_for_cid);

CREATE TABLE apikey
(
    id                   INTEGER  NOT NULL,
    name                 VARCHAR  NOT NULL,
    key_hash             VARCHAR  NOT NULL,
    key_prefix           VARCHAR  NOT NULL,
    betreiberstandort_id INTEGER  NOT NULL,
    created_at           DATETIME NOT NULL,
    expires_at           DATETIME NOT NULL,
    revoked_at           DATETIME,
    PRIMARY KEY (id),
    FOREIGN KEY (betreiberstandort_id) REFERENCES betreiberstandort (id)
);
CREATE INDEX ix_apikey_betreiberstandort_id ON apikey (betreiberstandort_id);
CREATE UNIQUE INDEX ix_apikey_key_hash ON apikey (key_hash);

CREATE TABLE nbstobetreiberstandort
(
    nbs_id               INTEGER NOT NULL,
    betreiberstandort_id INTEGER NOT NULL,
    PRIMARY KEY (nbs_id, betreiberstandort_id),
    FOREIGN KEY (nbs_id) REFERENCES nbs (id),
    FOREIGN KEY (betreiberstandort_id) REFERENCES betreiberstandort (id)
);

CREATE TABLE orgunit
(
    id         INTEGER NOT NULL,
    name       VARCHAR NOT NULL,
    short_code VARCHAR NOT NULL,
    nbs_id     INTEGER NOT NULL,
    parent_id  INTEGER,
    PRIMARY KEY (id),
    FOREIGN KEY (nbs_id) REFERENCES nbs (id),
    FOREIGN KEY (parent_id) REFERENCES orgunit (id)
);

CREATE TABLE researchunit
(
    id         INTEGER NOT NULL,
    name       VARCHAR NOT NULL,
    short_code VARCHAR NOT NULL,
    nbs_id     INTEGER NOT NULL,
    parent_id  INTEGER NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY (nbs_id) REFERENCES nbs (id),
    FOREIGN KEY (parent_id) REFERENCES orgunit (id)
);

CREATE TABLE researchunittobetreiberstandort
(
    research_unit_id     INTEGER NOT NULL,
    betreiberstandort_id INTEGER NOT NULL,
    cid                  VARCHAR NOT NULL,
    PRIMARY KEY (research_unit_id, betreiberstandort_id),
    FOREIGN KEY (research_unit_id) REFERENCES researchunit (id),
    FOREIGN KEY (betreiberstandort_id) REFERENCES betreiberstandort (id)
);

-- migrate:down
DROP TABLE researchunittobetreiberstandort;
DROP TABLE researchunit;
DROP TABLE orgunit;
DROP TABLE nbstobetreiberstandort;
DROP TABLE apikey;
DROP TABLE nbs;
DROP TABLE betreiberstandort;
