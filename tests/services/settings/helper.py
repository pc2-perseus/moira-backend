"""Settings test double independent of Pydantic and the process environment."""

from collections.abc import Mapping

from moira.services import SettingsService

TEST_SECRET = "test-secret-key-with-at-least-32-bytes"
JWT_LIFETIME_SECONDS = 3600
SESSION_MAX_SECONDS = 28800


class StaticSettingsService(SettingsService):
    def __init__(self, *, values: Mapping[str, str | int] | None = None):
        self._values: dict[str, str | int] = {
            "JWT_SECRET_KEY": TEST_SECRET,
            "JWT_LIFETIME_SECONDS": JWT_LIFETIME_SECONDS,
            "SESSION_MAX_SECONDS": SESSION_MAX_SECONDS,
            "SERVICE_TOKEN_LIFETIME_DAYS": 365,
            "OIDC_CALLBACK_URL": "http://localhost:9090/security/callback",
            "KEYCLOAK_SERVER_URL": "http://localhost:8080",
            "KEYCLOAK_REALM_NAME": "Moira",
            "KEYCLOAK_CLIENT_ID": "moira-backend",
            "KEYCLOAK_CLIENT_SECRET": "moira-dev-secret",
            "FRONTEND_URL": "http://localhost:5173/",
            "DATABASE_URL": "sqlite:var/database.db",
            "AUDIT_LOG_PATH": "var/audit.log",
        } | dict(values or {})

    def get(self, env: str) -> str | int:
        return self._values[env]
