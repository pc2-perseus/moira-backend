# Moira Backend

Moira is a simple web application for managing computing resource distribution in universities. There are two types of
universities: "Betreiberstandort" (provides resources) and "Nutzungsberechtigter Standort" (consumes resources, short
NBS).
After authenticating, the user can manage organization and research units for their NBS. Organization units are groups
of research units. Research can be viewed as individual computing projects. This constructs a tree hierarchy:

```text
University of Paderborn           (NBS)
├── Computer Science Department   (organization unit)
│   ├── meier                     (research unit)
│   └── mueller                   (research unit)
└── Physics Department            (organization unit)
    └── mctc                      (research unit)
```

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
| `SERVICE_TOKEN_LIFETIME_DAYS` | `365`                                     | Lifetime of [CLI-generated tokens](#2-generate-a-token-for-the-betreiberstandort)                                             |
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

## Self-hosting

What a Betreiberstandort needs to run Moira itself. The examples serve frontend and backend
on one host, `https://moira.example`:

1. **Keycloak:** Set up a realm, the backend client and the Community AAI identity provider
   as described in [Production Keycloak configuration](#production-keycloak-configuration),
   and register the broker with the operators of the Community AAI.
2. **Reverse proxy:** Serve everything over HTTPS, since the cookies are `Secure`. Route `/` to
   the Moira frontend and `/api` to the backend, stripping the prefix. Frontend
   and backend must be on the same site, because the login cookie is `SameSite=Lax`.
3. **Configuration:** Set at least these variables (see [Configuration](#configuration)):

   ```sh
   JWT_SECRET_KEY=...            # e.g. from: openssl rand -base64 48
   KEYCLOAK_SERVER_URL=https://keycloak.example
   KEYCLOAK_REALM_NAME=...
   KEYCLOAK_CLIENT_ID=moira-backend
   KEYCLOAK_CLIENT_SECRET=...
   OIDC_CALLBACK_URL=https://moira.example/api/security/callback
   FRONTEND_URL=https://moira.example/
   ROOT_PATH=/api
   ```

   Leave `UNIT_DELETION_ENABLED` unset. Start the frontend with `API_URL=https://moira.example/api`.
4. **Run:** Build the image and start it with a volume for `/app/var`. It holds the database and
   the audit log:

   ```sh
   docker build -t moira-backend .
   docker run -d --name moira-backend --restart unless-stopped -p 127.0.0.1:9090:9090 \
     --env-file moira.env -v moira-data:/app/var moira-backend
   ```

5. **Data:** Import Betreiberstandorte and NBS, then create resources and contingents, as
   described in [Loading site data](#loading-site-data).
6. **Operation:**
   - Back up the volume: `database.db` holds all data and `audit.log` the change history.
   - Rotate `audit.log`, e.g. with logrotate.
   - To update, rebuild the image and restart the container. Migrations run on startup.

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

Every running backend serves its API documentation:

| Path            | Content                 |
|-----------------|-------------------------|
| `/docs`         | Swagger UI              |
| `/redoc`        | ReDoc                   |
| `/openapi.json` | OpenAPI schema          |

Locally that is http://localhost:9090/docs. Behind a reverse proxy, prefix the paths
with `ROOT_PATH`, e.g. `https://moira.example/api/docs`. Protected routes accept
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

## Loading site data

Moira has no user interface for base data. A Betreiberstandort hosting Moira loads its
data in three steps: import Betreiberstandorte and NBS with `seed`, generate a token for
the Betreiberstandort, and create resources and NBS contingents through the API. NBS staff
then log in and distribute the contingents to their units.

The commands read the same [configuration](#configuration) as the app; `token` needs the
app's `JWT_SECRET_KEY`. Run the migrations first (Docker does so on startup). Locally, call
them with `uv run python -m moira.cli.<command>`; in a container started with
`--name moira-backend`, use `docker exec moira-backend /app/.venv/bin/python -m moira.cli.<command>`.

### 1. Import Betreiberstandorte and NBS

Describe the Betreiberstandorte, the NBS and which NBS may use which Betreiberstandort in a
YAML file. `id_for_cid` is the two-digit code used in CIDs (`<betreiberstandort>-<nbs>-<project>`):

```yaml
betreiberstandorte:
  - {id_for_cid: "01", name: "Standort Alpha", short_code: "ALPHA"}
nbs:
  - id_for_cid: "01"
    name: "Universität Siegen"
    short_code: "UNI-SI"
    authorized_group_id: "000001"   # optional, project part of a CID for PIs/PCs (6 digits)
    betreiberstandorte: ["01"]      # id_for_cid of Betreiberstandorte in this file
```

```sh
uv run python -m moira.cli.seed --file stammdaten.yaml --dry-run   # validate and report only
uv run python -m moira.cli.seed --file stammdaten.yaml
```

In Docker, pass the file on stdin:
`docker exec -i moira-backend /app/.venv/bin/python -m moira.cli.seed --file /dev/stdin < stammdaten.yaml`.

- Entries are matched by `id_for_cid`. Existing ones get `name`, `short_code` and
  `authorized_group_id` updated; an omitted `authorized_group_id` clears it.
- Missing links are added. Nothing is deleted, neither entries nor links.
- An NBS may only reference Betreiberstandorte listed in the same file, even if they already
  exist. Keep one complete file and import it again after every change.
- The import runs in one transaction; an invalid file changes nothing.

### 2. Generate a token for the Betreiberstandort

```sh
uv run python -m moira.cli.token \
  --subject standort-alpha \
  --name "Standort Alpha" \
  --email moira@standort-alpha.example \
  --betreiberstandort 01
```

The command prints only the JWT. It is valid for `SERVICE_TOKEN_LIFETIME_DAYS` and is not
renewed. Name and email identify its changes in the [audit log](#audit-log).
The token grants access to all NBS assigned to the Betreiberstandort when it is created;
generate a new one after assigning further NBS. The same `JWT_SECRET_KEY` must sign and
verify it, so changing the key invalidates all tokens.

Instead of `--betreiberstandort`, `--nbs-access '{"01":["01","02"]}'` generates a token
for NBS staff, e.g. for an external service. It maps NBS codes to Betreiberstandort codes.
Add `--authorized-group-ids '{"01":["000001"]}'` to restrict it to the units of these
group IDs, like a PI or PC.

### 3. Create resources and NBS contingents

All fields and routes are in the [API documentation](#api).
Send the token as `Authorization: Bearer <JWT>`. Only a Betreiberstandort token may create
or change resources and NBS contingents, and only its own. Neither can be deleted.

```sh
BACKEND=https://moira.example/api   # public backend URL
TOKEN=$(uv run python -m moira.cli.token --subject standort-alpha \
  --name "Standort Alpha" --email moira@standort-alpha.example --betreiberstandort 01)

# A resource of this Betreiberstandort's cluster
curl -X POST $BACKEND/resource \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name": "CPU core hours", "short_code": "cpu", "unit": "Mio. core-h",
       "unit_factor": 1000000, "type": "cumulative"}'

# The NBS and their IDs
curl $BACKEND/nbs -H "Authorization: Bearer $TOKEN"

# A contingent of that resource for one NBS
curl -X POST $BACKEND/nbs-contingent \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"nbs_id": 1, "resource_id": 1, "value": 10000000,
       "start_date": "2027-01-01T00:00:00Z", "end_date": "2028-01-01T00:00:00Z"}'
```

- `type` is `cumulative` for consumed amounts such as core hours, `snapshot` for amounts
  held at a time such as storage. `short_code` is unique per Betreiberstandort.
- Values are stored in the base unit. The frontend shows `value / unit_factor` followed by
  `unit`.
- `nbs_id` and `resource_id` are database IDs from the responses, not CID codes. The NBS
  must be assigned to the Betreiberstandort.
- Dates need a time zone. `PUT /resource/{id}` and `PUT /nbs-contingent/{id}` change
  entries. Once NBS staff distributed a contingent, only its period can be extended.

### Adding an NBS

1. Add the NBS to your seed file, with the Betreiberstandorte it may use.
2. Import the file again (step 1).
3. Generate a new Betreiberstandort token (step 2); older tokens do not include the NBS.
4. Create NBS contingents for it (step 3).

NBS staff get access through entitlements of the HPC.NRW Community AAI
([format](#mock-users)). `hpc_support_staff` (`rid=10000043-3`) with the CID
`<betreiberstandort>-<nbs>-<project>` grants full access to the NBS for that
Betreiberstandort; staff CIDs usually use `000000` as project. Add one CID per
Betreiberstandort the NBS uses. PIs (`10000041-7`) and PCs (`10000042-5`) only see the units
whose `authorized_group_id` equals the project part of their CID.

### Fixtures for local development

`uv run python -m moira.cli.fixture` loads test data matching the
[mock users](#mock-users). Repeated runs are safe. Do not run it in production.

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
