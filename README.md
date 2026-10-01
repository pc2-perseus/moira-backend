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

Start Keycloak and the mock SAML identity provider with Docker Compose:

```sh
docker compose up -d --wait
```

Keycloak imports the **Moira** realm automatically. The realm contains the
`mock-saml` SAML identity provider and the `moira-backend` OpenID Connect client.
The mock IdP trusts Keycloak as its service provider and posts signed SAML responses
to the realm's broker endpoint. Keycloak validates those signatures using the
certificate in the realm import and maps email, first name, and last name into
the user's profile.

| Service                | URL                                              | Credentials                                  |
|------------------------|--------------------------------------------------|----------------------------------------------|
| Keycloak admin console | http://localhost:8080/admin/                     | `admin` / `admin`                            |
| Moira account console  | http://localhost:8080/realms/Moira/account/      | Select **Mock SAML**, then use the mock user |
| Mock SAML user         | http://localhost:8081/sso/                       | `moira-user` / `moira-password`              |
| Mock IdP metadata      | http://localhost:8081/sso/saml2/idp/metadata.php | No credentials required                      |

To test the connection, open the Moira account console, click **Sign in**, and
select **Mock SAML**. Sign in with `moira-user` / `moira-password` and confirm
the profile if prompted on the first login. You should return to the account
console with the email `moira-user@example.com`.

Use `localhost` consistently. SAML redirects and entity IDs are configured with
these browser-facing URLs; replacing them with container names or `127.0.0.1`
can break the login flow. Both containers share the default Compose network.
The mock IdP image is pinned by digest and runs under `linux/amd64` emulation on
Apple Silicon because that image is published for AMD64.

### Backend integration settings

| Setting                         | Value                                                                 |
|---------------------------------|-----------------------------------------------------------------------|
| Realm                           | `Moira` (case-sensitive)                                              |
| OIDC issuer                     | `http://localhost:8080/realms/Moira`                                  |
| OIDC discovery                  | `http://localhost:8080/realms/Moira/.well-known/openid-configuration` |
| Client ID                       | `moira-backend`                                                       |
| Client secret                   | `moira-dev-secret`                                                    |
| Allowed callback                | `http://localhost:9090/security/callback`                             |
| SAML provider hint              | `kc_idp_hint=mock-saml`                                               |
| SAML service provider entity ID | `http://localhost:8080/realms/Moira`                                  |
| SAML assertion consumer URL     | `http://localhost:8080/realms/Moira/broker/mock-saml/endpoint`        |

The backend client uses the authorization code flow. The callback is reserved
for future integration: `moira/features/security/router.py` currently returns
a placeholder response from `/security/login` and does not implement the OIDC
redirect, callback, token exchange, or token validation. The account console
lets you test the SAML connection without implementing those routes first.

### Stop and reset

```sh
docker compose down
```

Realm configuration and brokered users persist in the `keycloak-data` volume.
Keycloak skips startup imports when the realm already exists. To apply edits to
`dev/keycloak/Moira-realm.json` from scratch, remove the development volume (this deletes the local realms and users),
then restart:

```sh
docker compose down -v
docker compose up -d --wait
```

This environment is for local development. Its HTTP ports bind to loopback,
and its passwords, client secret, and SAML signing key are intentionally public
test values. The checked-in certificate and key in `dev/mock-saml/certs` must
match the realm's `signingCertificate`; the certificate expires in September

2036. The IdP copies them into its container before startup so that upstream's
      permission changes do not modify the host files. Do not reuse these credentials
      or keys in a deployed environment.
