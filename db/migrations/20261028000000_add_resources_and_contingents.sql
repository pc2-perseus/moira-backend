-- migrate:up
CREATE TABLE resource
(
    id                   INTEGER NOT NULL,
    betreiberstandort_id INTEGER NOT NULL,
    name                 VARCHAR NOT NULL,
    short_code           VARCHAR NOT NULL,
    unit                 VARCHAR NOT NULL,
    unit_factor          INTEGER NOT NULL,
    type                 VARCHAR NOT NULL CHECK (type IN ('CUMULATIVE', 'SNAPSHOT')),
    PRIMARY KEY (id),
    UNIQUE (betreiberstandort_id, short_code),
    UNIQUE (id, betreiberstandort_id),
    FOREIGN KEY (betreiberstandort_id) REFERENCES betreiberstandort (id)
);
CREATE INDEX ix_resource_betreiberstandort_id ON resource (betreiberstandort_id);

CREATE TABLE nbscontingent
(
    id                   INTEGER  NOT NULL,
    nbs_id               INTEGER  NOT NULL,
    betreiberstandort_id INTEGER  NOT NULL,
    resource_id          INTEGER  NOT NULL,
    value                INTEGER  NOT NULL,
    start_date           DATETIME NOT NULL,
    end_date             DATETIME NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT positive_value CHECK (value > 0),
    CONSTRAINT end_after_start CHECK (end_date > start_date),
    FOREIGN KEY (nbs_id) REFERENCES nbs (id),
    FOREIGN KEY (betreiberstandort_id) REFERENCES betreiberstandort (id),
    FOREIGN KEY (nbs_id, betreiberstandort_id) REFERENCES nbstobetreiberstandort (nbs_id, betreiberstandort_id),
    FOREIGN KEY (resource_id, betreiberstandort_id) REFERENCES resource (id, betreiberstandort_id)
);
CREATE INDEX ix_nbscontingent_nbs_id ON nbscontingent (nbs_id);
CREATE INDEX ix_nbscontingent_resource_id ON nbscontingent (resource_id);

CREATE TABLE contingent
(
    id                INTEGER NOT NULL,
    nbs_contingent_id INTEGER NOT NULL,
    org_unit_id       INTEGER,
    research_unit_id  INTEGER,
    start_date        DATETIME NOT NULL,
    end_date          DATETIME NOT NULL,
    relative_share    INTEGER NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT one_associated_unit CHECK ((org_unit_id IS NULL) <> (research_unit_id IS NULL)),
    CONSTRAINT positive_relative_share CHECK (relative_share >= 1),
    CONSTRAINT end_after_start CHECK (end_date > start_date),
    FOREIGN KEY (nbs_contingent_id) REFERENCES nbscontingent (id),
    FOREIGN KEY (org_unit_id) REFERENCES orgunit (id),
    FOREIGN KEY (research_unit_id) REFERENCES researchunit (id)
);
CREATE INDEX ix_contingent_nbs_contingent_id ON contingent (nbs_contingent_id);

-- migrate:down
DROP TABLE contingent;
DROP TABLE nbscontingent;
DROP TABLE resource;
