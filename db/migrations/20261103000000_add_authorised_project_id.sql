-- migrate:up
ALTER TABLE orgunit ADD COLUMN authorised_project_id VARCHAR;
ALTER TABLE nbs ADD COLUMN authorised_project_id VARCHAR;

-- migrate:down
ALTER TABLE nbs DROP COLUMN authorised_project_id;
ALTER TABLE orgunit DROP COLUMN authorised_project_id;
