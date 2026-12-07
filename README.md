# Moira Backend

## Local development

Install [dbmate](https://github.com/amacneil/dbmate#installation)
(`brew install dbmate` on macOS), then run from this directory:

```sh
cp .env.dist .env
uv sync --frozen
dbmate up
uv run fastapi dev moira/main.py --port 9090
```

`.env.dist` holds working values for the local environment, see [Configuration](#configuration).
Start the [local authentication environment](#local-authentication-environment) for login.

## Configuration

The backend reads environment variables. The app, CLI commands, and dbmate also load
`.env` from the working directory; environment variables override it. Only
`JWT_SECRET_KEY` is required. All other defaults target the local environment, so set the
Keycloak and URL variables for every deployment.

| Variable                      | Default                                   | Purpose                                                                                       |
|-------------------------------|-------------------------------------------|-----------------------------------------------------------------------------------------------|
| `JWT_SECRET_KEY`              | required                                  | Signs JWTs and the login state; at least 32 bytes                                             |
| `DATABASE_URL`                | `sqlite:var/database.db`                  | SQLite database in dbmate's format, e.g. `sqlite:/data/database.db`                          |
| `AUDIT_LOG_PATH`              | `var/audit.log`                           | [Audit log](#audit-log) file                                                                  |
| `FRONTEND_URL`                | `http://localhost:5173/`                  | Redirect target after login and logout; its origin is the only allowed CORS origin            |
| `OIDC_CALLBACK_URL`           | `http://localhost:9090/security/callback` | Redirect URI registered in Keycloak                                                           |
| `KEYCLOAK_SERVER_URL`         | `http://localhost:8080`                   | Keycloak base URL, exactly as in the token issuer `<url>/realms/<realm>`                      |
| `KEYCLOAK_REALM_NAME`         | `Moira`                                   | Realm (case-sensitive)                                                                        |
| `KEYCLOAK_CLIENT_ID`          | `moira-backend`                           | OIDC client                                                                                   |
| `KEYCLOAK_CLIENT_SECRET`      | `moira-dev-secret`                        | OIDC client secret                                                                            |
| `JWT_LIFETIME_SECONDS`        | `3600`                                    | Lifetime of a login JWT; it is renewed while the session lasts                                |
| `SESSION_MAX_SECONDS`         | `28800` (8 hours)                         | Renewal limit from login; afterwards the user logs in again                                   |
| `SERVICE_TOKEN_LIFETIME_DAYS` | `365`                                     | Lifetime of [CLI-generated tokens](#cli-commands)                                             |
| `UNIT_DELETION_ENABLED`       | `false`                                   | Allows deleting org units and research units; `.env.dist` enables it, keep it off in production |
| `ROOT_PATH`                   | empty                                     | Docker only: prefix stripped by a reverse proxy, e.g. `/api`                                  |

Cookies are always `Secure`, so serve backend and frontend over HTTPS (browsers accept
`localhost` without it).

## Code structure

Paths are relative to `moira/`:

| Path | Purpose |
|---|---|
| `api/` | Routes, middleware, and HTTP handling |
| `cli/` | Token and fixture commands |
| `core/` | Shared constants and exceptions |
| `db/` | Database connections and sessions |
| `models/` | Database entities |
| `schemas/` | Request, response, and token schemas |
| `repositories/` | Queries and persistence |
| `services/` | Service interfaces and implementations |
| `container.py` | Dependency-injection configuration |
| `main.py` | Application setup and lifecycle |

Routes import `Depends` from `moira.api` and inject container values using defaults,
such as `user: User = Depends(Container.services.current_user)`. This helper wraps
FastAPI's `Depends` around `Provide`; keep `@inject` on the endpoint. To inject a
provider itself, use `Depends(Container.services.clock.provider)`. Declare request
parameters before injected defaults, retaining `Annotated` for `Query` and `Path`
validation. Ordinary function dependencies use FastAPI's `Depends` directly.

The app stores its container at `app.state.container`. CLI commands inherit from
`cli/base.py`'s `Command`.

The services container exposes settings, clock, request storage, and authentication
providers through `Container.services`: `settings`, `clock`, `request`,
`current_request`, `jwt`, `security`, `current_user`, `transactions`, `keycloak`,
`entitlements`, and `login`. The `current_request` and `current_user` callable providers
resolve the current request and authenticated user on demand. Middleware resets
the nested request store and security for each request.

The DB container in `db/container.py` receives a URL and an audit-trail provider from
the main container. It exposes `Container.db.database`, the audited request session
`Container.db.session`, and `Container.db.session_factory` for unaudited CLI sessions.
Repositories use the same request session; audit-log ownership remains in the main
container.

## Checks

dbmate is required for the retained test suite:

```sh
uv run pytest
uv run ruff check .
```

## Docker

```sh
docker build -t moira-backend .
docker run --rm -p 9090:9090 --env-file .env \
  -v moira-data:/app/var moira-backend
```

Startup runs `dbmate up` before FastAPI. The volume persists the SQLite database.
The API and docs are at http://localhost:9090 and http://localhost:9090/docs.
For a proxy that strips `/api`, set `ROOT_PATH=/api` on the container; it is passed to
`fastapi run --root-path`. Outside Docker, pass `--root-path /api` yourself.

## Local authentication environment

Start Keycloak with Docker Compose:

```sh
docker compose up -d --wait
```

Keycloak imports two realms automatically:

- **Moira** is the realm the backend talks to. It contains the `moira-backend`
  OpenID Connect client and the `caai` identity provider.
- **caai-mock** stands in for the HPC.NRW Community AAI (`login.hpc.nrw`, a
  RegApp instance). It holds the test users and releases their entitlements
  through the `voperson` scope as the `eduperson_entitlement` claim, like RegApp
  does.

The login chain mirrors production: backend -> Moira realm -> `caai` identity
provider -> user logs in at the (mock) Community AAI. The Moira realm copies
`eduperson_entitlement` to the brokered user on every login (`syncMode: FORCE`)
and adds it as a multi-valued claim to the ID token, access token, and userinfo
response of `moira-backend`.

| Service                | URL                                                          | Credentials                                |
|------------------------|--------------------------------------------------------------|--------------------------------------------|
| Keycloak admin console | http://localhost:8080/admin/                                 | `admin` / `admin`                          |
| Moira account console  | http://localhost:8080/realms/Moira/account/                  | Select the Community AAI, then a mock user |
| Mock CAAI users        | http://localhost:8080/admin/master/console/#/caai-mock/users | see below                                  |

### Mock users

All mock users have the password `moira-password`.

| Username          | Entitlements                                                                                                     |
|-------------------|------------------------------------------------------------------------------------------------------------------|
| `staff-siegen`    | `hpc_support_staff` for CIDs `01-01-000000` and `02-01-000000`, plus an unrelated entitlement                    |
| `staff-muenster`  | `hpc_support_staff` for CID `01-02-000000`                                                                       |
| `staff-multi`     | `hpc_support_staff` for CIDs `02-01-000000` and `01-02-000000`: NBS 01 with provider 02, NBS 02 with provider 01 |
| `pi-siegen`       | `hpc_project_pi` and `hpc_project_member` for CID `01-01-000001`, no staff role: restricted to OrgUnit subtrees with `authorized_group_id` `000001` |
| `pc-siegen`       | `hpc_project_pc` and `hpc_project_member` for CID `01-01-000002`, no staff role: restricted to project `000002`  |
| `pi-multi`        | PI for `01-01-000001` and `01-02-000002`, PC for `01-01-000003`, member only for `01-01-000004` (grants nothing): NBS 01 projects `000001` and `000003`, NBS 02 project `000002` |
| `no-entitlements` | none (the claim is absent from the token)                                                                        |

Users with `hpc_support_staff` (`10000043-3`) have full access to their NBS. Users with
`hpc_project_pi` (`10000041-7`) or `hpc_project_pc` (`10000042-5`) can log in as well, but
only see the OrgUnits (and their descendants) whose `authorized_group_id` equals the
project part of one of their PI/PC CIDs. These group IDs are stored per NBS in the JWT
claim `authorized_group_ids`; an NBS with a staff entitlement is never restricted.

Entitlements follow the HPC.nrw context role format:

```
urn:geant:dfn.de:idm.nrw:<site>:contextrole:rid=<role id>:rname=<role name>:cid=<operator>-<nbs>-<project>:cname=<context name>
```

The Siegen users carry a `#idp.uni-siegen.example` suffix, because RegApp can
append the home IdP's hostname as authority; `staff-muenster` has none, so both
variants are covered. The operator and NBS IDs and the all-zero project part of
the staff CIDs are made-up test values.

To change a user's entitlements, edit the `eduperson_entitlement` attribute in
the **caai-mock** realm (admin console or admin API). The change reaches Moira
tokens with that user's next login.

To test the connection, open the Moira account console, click **Sign in**, and
select **HPC.NRW Community AAI (mock)**. Sign in with one of the mock users. You
should return to the account console with that user's email.

Use `localhost` consistently. Redirects and issuers are configured with these
browser-facing URLs; replacing them with `127.0.0.1` can break the login flow.

### Backend integration settings

| Setting                | Value                                                                  |
|------------------------|------------------------------------------------------------------------|
| Realm                  | `Moira` (case-sensitive)                                               |
| OIDC issuer            | `http://localhost:8080/realms/Moira`                                   |
| OIDC discovery         | `http://localhost:8080/realms/Moira/.well-known/openid-configuration`  |
| Client ID              | `moira-backend`                                                        |
| Client secret          | `moira-dev-secret`                                                     |
| Allowed callback       | `http://localhost:9090/security/callback`                              |
| Identity provider hint | `kc_idp_hint=caai`                                                     |
| Entitlement claim      | `eduperson_entitlement` (list of strings, absent if the user has none) |

The mock realm's client for the broker is `moira-keycloak` with the secret
`caai-mock-dev-secret`. It also allows the password grant, so you can inspect
what the mock CAAI releases without a browser:

```sh
curl -s http://localhost:8080/realms/caai-mock/protocol/openid-connect/token \
  -d grant_type=password -d client_id=moira-keycloak -d client_secret=caai-mock-dev-secret \
  -d username=staff-siegen -d password=moira-password -d scope="openid voperson"
```

The backend uses the authorization code flow. `/security/login` redirects to
Keycloak; the callback validates the response, sets the JWT cookie, and redirects
to `FRONTEND_URL` (http://localhost:5173/ locally). Use `localhost` for both apps.

For logout, allow the exact `FRONTEND_URL` in the **Moira** realm client's
**Valid post logout redirect URIs**. The **caai-mock** realm's `moira-keycloak`
client also needs `http://localhost:8080/realms/Moira/broker/caai/endpoint/logout_response`.
Update persisted client settings in the admin console when changing these URLs.

### Stop and reset

```sh
docker compose down
```

Realm configuration and brokered users persist in the `keycloak-data` volume.
Keycloak skips startup imports when the realm already exists. To apply edits to
the realm files in `dev/keycloak` from scratch, remove the development volume (this deletes the local realms and users),
then restart:

```sh
docker compose down -v
docker compose up -d --wait
```

This environment is for local development. Its HTTP port binds to loopback,
and its passwords and client secrets are intentionally public test values. Do
not reuse them in a deployed environment.

## API

See `/docs` or `/openapi.json` for the full contract. Protected routes accept
the same JWT via the `jwt_data` cookie or `Authorization: Bearer <JWT>`;
a supplied Authorization header takes precedence.

Use `/nbs` to discover accessible sites, then request each site's flat records:

```text
GET /org-unit?nbs_id=1
GET /research-unit?nbs_id=1
GET /betreiberstandorte?nbs_id=1
```

Responses use wrappers such as `{"org-units": [...]}`; the frontend builds the tree.

NBS records are read-only except for the authorized group ID (the 6-digit project part
of a CID, meant for PIs/PCs without a staff role). Set or change it with
`PUT /nbs/{id}/authorized-group-id` and the body `{"authorized_group_id": "000001"}`;
`null` clears it. The field is required in the body. The caller needs a grant for that NBS.
The token's `nbs_access` grants control reads and writes. `/admin` routes were removed;
clients use the routes above, and legacy provider-scoped JWTs must be regenerated.

## CLI commands

Commands read `.env` and initialize the database connection.
Generate a fixed-expiry JWT with explicit identity and grants:

```sh
uv run python -m moira.cli.token \
  --subject external-service \
  --name "External Service" \
  --email service@example.org \
  --nbs-access '{"01":["01","02"],"02":["03"]}'
```

Grants map NBS codes to provider codes, preserving leading zeros. The command prints
only the JWT. `SERVICE_TOKEN_LIFETIME_DAYS` defaults to 365.
Use `--authorized-group-ids '{"01":["000001"]}'` with `--nbs-access` to restrict
access to the subtrees granted by these group IDs.
A token for a Betreiberstandort (e.g. to manage its resources) is generated with
`--betreiberstandort 01` instead of `--nbs-access`; the two options are mutually exclusive.
Browser login tokens renew within `SESSION_MAX_SECONDS`; generated tokens do not renew.

Load fixture data matching the mock users; repeated runs are safe:

```sh
dbmate up
uv run python -m moira.cli.fixture
```

Import base data (Betreiberstandorte, NBS and which NBS may use which Betreiberstandort)
from a YAML file kept outside the repository:

```yaml
betreiberstandorte:
  - {id_for_cid: "01", name: "Standort Alpha", short_code: "ALPHA"}
nbs:
  - id_for_cid: "01"
    name: "Universität Siegen"
    short_code: "UNI-SI"
    authorized_group_id: "000001"   # optional, project part of a CID (6 digits)
    betreiberstandorte: ["01"]   # references id_for_cid of the Betreiberstandorte
```

```sh
dbmate up
uv run python -m moira.cli.seed --file stammdaten.yaml --dry-run   # validate and report only
uv run python -m moira.cli.seed --file stammdaten.yaml
```

Entries are matched by `id_for_cid` (two digits); existing ones get `name`,
`short_code` and `authorized_group_id` updated (an omitted `authorized_group_id`
clears it), missing links are added, nothing is deleted. The whole import
runs in one transaction, so invalid files change nothing.

## Audit log

Every change to OrgUnits, ResearchUnits, NBSContingents and Contingents made through the
API is written to a dedicated audit log file (`AUDIT_LOG_PATH`, default `var/audit.log`).
The file contains nothing but audit entries. Changes by the CLI commands are not logged.

One line per entry, written only after the change was committed:

```
<timestamp UTC> request=<id> actor="<name> <<email>>" <ACTION> <table>#<id> <column>: <old> -> <new>; ...
```

- `INSERT`, `UPDATE` and `DELETE` list the changed columns (`null` for no value). Cascaded
  deletes are logged as well.
- `CONTINGENT_ASSIGN` and `CONTINGENT_REMOVE` describe the change of a share of a unit.
  The ended and continued phases it causes follow as row entries with the same `request` ID.
  Both are logged because a single assignment changes several rows: it ends the running
  phase, creates a new one and cuts and continues the phases of siblings and children.
  The row entries only show these technical phase changes and which other units were
  affected. The intent ("unit X: share 3 -> 5, effective from tomorrow") is not visible in
  any single row, so the business entry states it in one line with the old and new value.
- The file is reopened after a rotation (e.g. by logrotate).

## Database migrations

SQL migrations live in `db/migrations/` and use dbmate's up/down sections:

```sh
dbmate new describe_change
dbmate up
```

Run migrations before local startup or fixtures; Docker applies them automatically.
Keep SQLModel definitions consistent with the schema. The initial migration targets
fresh databases; existing databases without dbmate history need an explicit transition.

## Production Keycloak configuration

Placeholders: `<keycloak>`, `<backend>` and `<frontend>` are the public HTTPS
base URLs of Keycloak, this backend and the frontend; `<realm>` is the Keycloak
realm; `<caai>` is the issuer of the HPC.NRW Community AAI, expected to be
`https://login.hpc.nrw/oidc/realms/<caai-realm>`. The realm files in
`dev/keycloak` show the same setup for the local environment.

### Realm

| Setting                    | Value                                                                                                   |
|----------------------------|---------------------------------------------------------------------------------------------------------|
| User profile attribute     | `eduperson_entitlement`, multivalued, view and edit: admin only                                         |
| SSO session max (optional) | same as `SESSION_MAX_SECONDS` (8 hours), so a re-login after the session cap fetches fresh entitlements |

### Client for the backend

| Setting                         | Value                                                                                                 |
|---------------------------------|-------------------------------------------------------------------------------------------------------|
| Client ID                       | `moira-backend` (`KEYCLOAK_CLIENT_ID`)                                                                |
| Client authentication           | on (confidential), secret in `KEYCLOAK_CLIENT_SECRET`                                                 |
| Flows                           | standard flow only                                                                                    |
| Valid redirect URIs             | `<backend>/security/callback`                                                                         |
| Valid post logout redirect URIs | `<frontend>` (the value of `FRONTEND_URL`)                                                            |
| Mapper                          | User Attribute `eduperson_entitlement` to claim `eduperson_entitlement`, multivalued, in the ID token |

### Identity provider for the Community AAI

| Setting              | Value                                                                                       |
|----------------------|---------------------------------------------------------------------------------------------|
| Type                 | OpenID Connect v1.0                                                                         |
| Alias                | `caai` (the backend sends `kc_idp_hint=caai`)                                               |
| Discovery            | `<caai>/.well-known/openid-configuration`                                                   |
| Client ID and secret | issued by the operators of the Community AAI                                                |
| Scopes               | `openid profile email voperson`                                                             |
| Sync mode            | Force, so entitlements are updated on every login                                           |
| Mapper               | Attribute Importer: claim `eduperson_entitlement` to user attribute `eduperson_entitlement` |

The operators of the Community AAI have to register for this client:

| Setting                  | Value                                                            |
|--------------------------|------------------------------------------------------------------|
| Redirect URI             | `<keycloak>/realms/<realm>/broker/caai/endpoint`                 |
| Post logout redirect URI | `<keycloak>/realms/<realm>/broker/caai/endpoint/logout_response` |
| Released claims          | `eduperson_entitlement` in addition to name and email            |

The Community AAI side (issuer, the `voperson` scope, logout support) is taken
from the RegApp documentation and has not been confirmed against
`login.hpc.nrw` yet.

### Backend environment

Set `KEYCLOAK_SERVER_URL=<keycloak>`, `KEYCLOAK_REALM_NAME=<realm>`,
`OIDC_CALLBACK_URL=<backend>/security/callback`, `FRONTEND_URL=<frontend>` and the client
secret; see [Configuration](#configuration) for all variables.
