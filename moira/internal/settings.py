from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    jwt_secret_key: str
    # how long is a JWT valid?
    jwt_lifetime_seconds: int = 3600

    # how long should a user be logged in?
    session_max_seconds: int = 60 * 60 * 8

    # how long is an API key valid?
    api_key_lifetime_days: int = 365

    # OpenID Connect callback URL which Keucloak will call after login
    oidc_callback_url: str = "http://localhost:9090/security/callback"

    keycloak_server_url: str = "http://localhost:8080"
    keycloak_realm_name: str = "Moira"
    keycloak_client_id: str = "moira-backend"
    keycloak_client_secret: str = "moira-dev-secret"

    frontend_url: str = "http://localhost:5173/"

    database_url: str = "sqlite:///database.db"

    # URL prefix under which a reverse proxy serves the backend (e.g. "/api").
    # The proxy strips the prefix; FastAPI needs it to build the correct
    # OpenAPI URL for the Swagger UI. Empty if served without a prefix.
    root_path: str = ""

    @field_validator("jwt_secret_key")
    @classmethod
    def _check_jwt_secret_key(cls, v: str) -> str:
        if len(v.encode()) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 bytes")
        return v
