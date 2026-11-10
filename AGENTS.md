# Moira Backend

## Commands

- Test: `uv run pytest` (needs `dbmate`)
- Before every commit: `uv run ruff check` and `uv run ruff format`

## Architecture

FastAPI app on SQLModel/SQLite, wired with `dependency-injector` in `moira/container.py`.
Layers, from request to database:

- `api/endpoints/`: routes; import `Depends` from `moira.api` and inject with `param: Type = Depends(Container.…)`; keep
  `@inject` and put request parameters first
- `services/`: interfaces in `base.py`, implementations in sibling files (`repository.py`, `jwt.py`, …); rules such as
  access, validation and contingent phases live here
- `repositories/`: queries and commits, one per model
- `models/`: SQLModel tables; `schemas/`: request/response models

`container.db.session` is one session per HTTP request and is audited. CLI commands use
`container.db.session_factory` instead and are not audited. The DB container receives
its URL and audit-trail provider from the main container. Directory overview: README,
"Code structure".

## Migrations

Plain SQL files in `db/migrations/`, run by `dbmate`:

- Create: `dbmate new describe_change`, then fill the `-- migrate:up` and `-- migrate:down` sections
- Apply: `dbmate up`
- Keep the SQLModel definitions in `moira/models/` in sync with the schema by hand; there is no autogeneration.
  `tests/db/test_schema_sync.py` names every table, column, unique key or foreign key that differs
- Constraints on existing tables: add SQLite triggers (`RAISE(ABORT, …)`) or indexes instead of recreating the table,
  which forces recreating every table that references it. Example: `db/migrations/*unit_short_code*.sql`

## Gotchas

- New setting: add the field in `services/settings/pydantic.py`; `tests/services/settings/test_settings_sync.py` names
  every other place that is missing
- Audit log: changes to `OrgUnit`, `ResearchUnit`, `NBSContingent` and `Contingent` must go through the ORM; bulk
  statements (`session.exec(update(...))`) bypass the audit events
- Tests share one module-level container (`tests/conftest.py`): shut down new `Resource` providers in the `container`
  fixture teardown
- `short_code` of `OrgUnit`/`ResearchUnit`: format in `schemas/short_code.py`, uniqueness per NBS and immutability in
  `services/validation/short_code.py` plus migration triggers. NBS, Betreiberstandort and Resource have their own rules
- Response keys use hyphens (`org-unit`, `research-units`) via `serialization_alias`
