-- migrate:up
ALTER TABLE nbs RENAME COLUMN authorised_project_id TO authorized_group_id;
ALTER TABLE orgunit RENAME COLUMN authorised_project_id TO authorized_group_id;

-- migrate:down
ALTER TABLE orgunit RENAME COLUMN authorized_group_id TO authorised_project_id;
ALTER TABLE nbs RENAME COLUMN authorized_group_id TO authorised_project_id;
