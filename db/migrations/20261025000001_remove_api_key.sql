-- migrate:up
DROP TABLE apikey;

-- migrate:down
-- Previously issued API keys cannot be recovered by rolling back this migration.
CREATE TABLE apikey (
    id INTEGER NOT NULL,
    name VARCHAR NOT NULL,
    key_hash VARCHAR NOT NULL,
    key_prefix VARCHAR NOT NULL,
    betreiberstandort_id INTEGER NOT NULL,
    created_at DATETIME NOT NULL,
    expires_at DATETIME NOT NULL,
    revoked_at DATETIME,
    PRIMARY KEY (id),
    FOREIGN KEY (betreiberstandort_id) REFERENCES betreiberstandort (id)
);
CREATE INDEX ix_apikey_betreiberstandort_id ON apikey (betreiberstandort_id);
CREATE UNIQUE INDEX ix_apikey_key_hash ON apikey (key_hash);
