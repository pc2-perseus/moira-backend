# Moira Backend

## Docker

Build and run the FastAPI app:

```sh
docker build -t moira-backend .
docker run --rm -p 9090:9090 moira-backend
```

The app is available at http://localhost:9090 and the API docs at
http://localhost:9090/docs. The image installs dependencies from `uv.lock`.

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

| Service                | URL                                         | Credentials                         |
|------------------------|---------------------------------------------|-------------------------------------|
| Keycloak admin console | http://localhost:8080/admin/                | `admin` / `admin`                   |
| Moira account console  | http://localhost:8080/realms/Moira/account/ | Select the Community AAI, then a mock user |
| Mock CAAI users        | http://localhost:8080/admin/master/console/#/caai-mock/users | see below      |

### Mock users

All mock users have the password `moira-password`.

| Username          | Entitlements                                                                          |
|-------------------|---------------------------------------------------------------------------------------|
| `staff-siegen`    | `hpc_support_staff` for CIDs `01-01-000000` and `02-01-000000`, plus an unrelated entitlement |
| `staff-muenster`  | `hpc_support_staff` for CID `01-02-000000`                                            |
| `staff-multi`     | `hpc_support_staff` for CIDs `02-01-000000` and `01-02-000000`: NBS 01 with provider 02, NBS 02 with provider 01 |
| `pi-siegen`       | `hpc_project_pi` and `hpc_project_member` for CID `01-01-000001`, no staff role       |
| `no-entitlements` | none (the claim is absent from the token)                                             |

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

| Setting                | Value                                                                 |
|------------------------|-----------------------------------------------------------------------|
| Realm                  | `Moira` (case-sensitive)                                              |
| OIDC issuer            | `http://localhost:8080/realms/Moira`                                  |
| OIDC discovery         | `http://localhost:8080/realms/Moira/.well-known/openid-configuration` |
| Client ID              | `moira-backend`                                                       |
| Client secret          | `moira-dev-secret`                                                    |
| Allowed callback       | `http://localhost:9090/security/callback`                             |
| Identity provider hint | `kc_idp_hint=caai`                                                    |
| Entitlement claim      | `eduperson_entitlement` (list of strings, absent if the user has none) |

The mock realm's client for the broker is `moira-keycloak` with the secret
`caai-mock-dev-secret`. It also allows the password grant, so you can inspect
what the mock CAAI releases without a browser:

```sh
curl -s http://localhost:8080/realms/caai-mock/protocol/openid-connect/token \
  -d grant_type=password -d client_id=moira-keycloak -d client_secret=caai-mock-dev-secret \
  -d username=staff-siegen -d password=moira-password -d scope="openid voperson"
```

The backend client uses the authorization code flow. `/security/login`
redirects to Keycloak with the `caai` hint; the callback in
`moira/features/security/router.py` exchanges and validates the token, then
redirects to `FRONTEND_URL` (http://localhost:5173/ by default). The backend
allows credentialed API requests from that frontend origin. Keep the frontend
and backend on `localhost` during local development so the session cookie is
sent with those requests.

For logout, the **Moira** realm's `moira-backend` client must allow the exact
`FRONTEND_URL` under **Valid post logout redirect URIs** (`http://localhost:5173/`
locally). Existing realms keep their persisted settings when the import file
changes. Update this field in the admin console under **Clients → moira-backend →
Settings → Logout settings**, then save; no volume reset is needed. Change this
setting alongside `FRONTEND_URL` when using another frontend address.

For the full mock CAAI logout chain, also check the **caai-mock** realm's
`moira-keycloak` client. Its **Valid post logout redirect URIs** must include
`http://localhost:8080/realms/Moira/broker/caai/endpoint/logout_response`, matching
`dev/keycloak/caai-mock-realm.json`.

### Stop and reset

```sh
docker compose down
```

Realm configuration and brokered users persist in the `keycloak-data` volume.
Keycloak skips startup imports when the realm already exists. To apply edits to
the realm files in `dev/keycloak` from scratch, remove the development volume
(this deletes the local realms and users), then restart:

```sh
docker compose down -v
docker compose up -d --wait
```

This environment is for local development. Its HTTP port binds to loopback,
and its passwords and client secrets are intentionally public test values. Do
not reuse them in a deployed environment.

## API contract

Workspace endpoints use the signed-in user's session cookie. Administrative
endpoints under `/admin` use `X-API-Key` and retain provider-based scoping.

| Method | Path | Response key |
|--------|------|--------------|
| GET | `/nbs` | `nbs` (list of complete site trees) |
| GET | `/org-unit` | `org-units` (root organizations with descendants) |
| POST | `/org-unit` | `org-unit` (object) |
| GET | `/research-unit` | `research-units` (list) |
| GET | `/org-unit/{id}/research-units` | `research-units` (list) |
| POST | `/research-unit` | `research-unit` (object) |
| PUT | `/org-unit/{id}` | `org-unit` (object) |
| PUT | `/research-unit/{id}` | `research-unit` (object) |
| GET | `/admin/nbs` | `nbs` (list of complete site trees) |
| GET | `/admin/nbs/{id}` | `nbs` (complete site tree) |
| GET | `/security/me` | `user` (object) |

The backend has separate `nbs`, `org_units`, and `research_units` feature packages
with their routers, services, database models, and request/response models.
The `betreiberstandorte` package owns the provider database model embedded in NBS
responses. The NBS feature also owns the admin router. Association tables live
in `moira/internal/links.py`; all models are
registered through `moira/internal/database.py`. The package split preserves
existing table names and relationships. Requiring research parents now needs the
SQLite migration described below for existing databases.

`GET /nbs` lists all database NBS named in the user's staff entitlements, sorted
by name and ID. Unknown NBS codes are omitted; no matching records returns
`{"nbs": []}`. It does not require an active NBS.

NBS read models contain `org_units` and `betreiberstandorte`. Organizations
recursively contain `org_units` and `research_units`; research units are leaves
and always belong to an organization. NBS responses do not contain a
`research_units` field. Arrays are always present, even when empty, and siblings
and providers are sorted by case-insensitive name, then ID. The user and admin
NBS endpoints share this shape while keeping their existing access scopes.
Embedded user providers intersect each NBS's database links with its own staff
grants; embedded admin providers contain only the API key's provider. Trees and
providers use bulk queries instead of loading individual ORM relationships.

`GET /org-unit` returns only root organizations, with their complete subtrees.
Organization create/update responses return the affected subtree. Research
listings return leaf records; `/org-unit/{id}/research-units` lists only that
organization's immediate research children. Read responses omit `parent_id`;
`nbs_id` remains on organization and research records. The database and write
request models retain `parent_id` for attaching or moving units. Research writes
require a non-null parent in the selected NBS: missing/null parents return 422,
and unknown or foreign-site parents return 404. Organization
updates reject self/descendant cycles with 400. Existing cyclic or orphaned
organization links are rooted at their NBS for reads, without losing or
duplicating records. Research units must have valid same-NBS parents; the
migration rejects invalid existing research records instead of reparenting them.
Session claims are unchanged.

All session-authenticated org-unit and research-unit endpoints require
the `nbs_id` query parameter, including POST, PUT, and nested research listings.
For example, `GET /org-unit?nbs_id=1` lists org units for that NBS. An ungranted or
unknown NBS ID returns 403; missing or invalid IDs return 422. Embedded providers
intersect each NBS's staff grants with its database links. Grants from
one NBS never supply provider access in another. Admin API-key endpoints keep
their existing provider-based scope and do not require this parameter.

JSON resource responses are objects, for example `{"org-units": []}` for an empty
list and `{"user": {"name": "Stella Siegen", "email": "staff-siegen@example.com",
"nbs_access": {"01": ["01", "02"]}}}` for the current user. `nbs_access` maps NBS
codes to provider codes; these are entitlement codes, not database IDs. Login
retains all staff NBS/provider pairings, and session renewal preserves them.
Old single-NBS session cookies return 401 and require signing in again; this
session format does not require a database migration.
Create and update responses contain the saved resource, including its ID.
URL paths and resource wrapper keys use hyphens; payload fields such as
`short_code`, `org_units`, and write-only `parent_id` retain underscores.
Error responses retain their `detail` field.

The old `/frontend/org_data`, `/api/org_data`, and `/admin/org-unit` routes,
along with resource routes previously nested under `/org-unit`, have been
replaced without compatibility aliases. `/security/login`, `/security/callback`, and
`/security/logout` continue to redirect the browser; their paths and OIDC query
parameters have not changed. The root endpoint still returns `{"Hello": "World"}`.
The complete generated contract is available at `/docs` and `/openapi.json`.

The frontend reads all hierarchies and scoped providers from `/nbs` and displays
sites as selectable tree roots. It makes no separate provider or unit requests.
The standalone `/betreiberstandorte` endpoint has been removed; providers are embedded
in each NBS response and filtered by that NBS's user grants.
To try multiple sites, sign in as `staff-multi`
with `moira-password`. Existing Keycloak realms skip import updates: add only
that new user from `dev/keycloak/caai-mock-realm.json` through the admin console
or API, preserving the existing users and realm settings.

## Research-parent migration for existing SQLite databases

Stop the backend and back up its database, then run from this project directory:

```sh
uv run python -m moira.internal.migrations.research_parent
```

The command uses `DATABASE_URL`, defaulting to `sqlite:///database.db`; an explicit
`--database-url` overrides it. It opens an existing SQLite file and does not need
OIDC or JWT settings. Restart the backend after success. Fresh databases created
from the current models already have the constraint.

The migration checks every research parent for null, missing organizations, and
NBS mismatches. Invalid rows are reported by ID and must be assigned valid
parents before retrying; the migration changes no data in that case. It rebuilds
`researchunit` transactionally with `parent_id NOT NULL`, preserving IDs, provider
links/CIDs, indexes, triggers, and foreign keys. Verification failures roll back
the table rebuild. Repeating a successful migration is a no-op.

## Fixture data for manual testing

`moira/internal/fixtures.py` fills the database with Betreiberstandorte, NBS,
org units and research units that match the mock users above (the CIDs of
their entitlements). The module docstring lists which user ends up with which
scope.

```sh
JWT_SECRET_KEY=dev-secret-key-at-least-32-bytes-long uv run python -m moira.internal.fixtures
```

The settings require `JWT_SECRET_KEY`; use the same value and `DATABASE_URL`
as the running app, otherwise the fixtures land in a different database.
Running the command again is safe, existing entries are not duplicated.

## Production Keycloak configuration

Placeholders: `<keycloak>`, `<backend>` and `<frontend>` are the public HTTPS
base URLs of Keycloak, this backend and the frontend; `<realm>` is the Keycloak
realm; `<caai>` is the issuer of the HPC.NRW Community AAI, expected to be
`https://login.hpc.nrw/oidc/realms/<caai-realm>`. The realm files in
`dev/keycloak` show the same setup for the local environment.

### Realm

| Setting                               | Value                                                          |
|---------------------------------------|----------------------------------------------------------------|
| User profile attribute                | `eduperson_entitlement`, multivalued, view and edit: admin only |
| SSO session max (optional)            | same as `SESSION_MAX_SECONDS` (8 hours), so a re-login after the session cap fetches fresh entitlements |

### Client for the backend

| Setting                         | Value                                              |
|---------------------------------|----------------------------------------------------|
| Client ID                       | `moira-backend` (`KEYCLOAK_CLIENT_ID`)             |
| Client authentication           | on (confidential), secret in `KEYCLOAK_CLIENT_SECRET` |
| Flows                           | standard flow only                                 |
| Valid redirect URIs             | `<backend>/security/callback`                      |
| Valid post logout redirect URIs | `<frontend>` (the value of `FRONTEND_URL`)         |
| Mapper                          | User Attribute `eduperson_entitlement` to claim `eduperson_entitlement`, multivalued, in the ID token |

### Identity provider for the Community AAI

| Setting         | Value                                                                  |
|-----------------|------------------------------------------------------------------------|
| Type            | OpenID Connect v1.0                                                    |
| Alias           | `caai` (the backend sends `kc_idp_hint=caai`)                          |
| Discovery       | `<caai>/.well-known/openid-configuration`                              |
| Client ID and secret | issued by the operators of the Community AAI                      |
| Scopes          | `openid profile email voperson`                                        |
| Sync mode       | Force, so entitlements are updated on every login                      |
| Mapper          | Attribute Importer: claim `eduperson_entitlement` to user attribute `eduperson_entitlement` |

The operators of the Community AAI have to register for this client:

| Setting                  | Value                                                         |
|--------------------------|---------------------------------------------------------------|
| Redirect URI             | `<keycloak>/realms/<realm>/broker/caai/endpoint`              |
| Post logout redirect URI | `<keycloak>/realms/<realm>/broker/caai/endpoint/logout_response` |
| Released claims          | `eduperson_entitlement` in addition to name and email         |

The Community AAI side (issuer, the `voperson` scope, logout support) is taken
from the RegApp documentation and has not been confirmed against
`login.hpc.nrw` yet.

### Backend environment

| Variable                 | Value                                                        |
|--------------------------|--------------------------------------------------------------|
| `KEYCLOAK_SERVER_URL`    | `<keycloak>`, exactly as it appears in the token issuer `<keycloak>/realms/<realm>` |
| `KEYCLOAK_REALM_NAME`    | `<realm>` (case-sensitive)                                   |
| `KEYCLOAK_CLIENT_ID`     | `moira-backend`                                              |
| `KEYCLOAK_CLIENT_SECRET` | the client secret from Keycloak                              |
| `OIDC_CALLBACK_URL`      | `<backend>/security/callback`                                |
| `FRONTEND_URL`           | `<frontend>`                                                 |
| `JWT_SECRET_KEY`         | random secret with at least 32 bytes                         |
| `ROOT_PATH`              | optional; prefix of the reverse proxy, e.g. `/api` (the proxy must strip it) |

The backend sets its cookies with the `Secure` flag, so backend and frontend
must be served over HTTPS.
