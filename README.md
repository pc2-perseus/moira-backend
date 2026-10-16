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
`moira/features/security/router.py` does not yet implement the token exchange
or token validation.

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
