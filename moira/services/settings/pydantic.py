from pathlib import Path
from typing import overload

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from moira.services import SettingsService
from moira.services.settings import BooleanSetting, IntegerSetting, StringSetting


class _Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file_encoding="utf-8", extra="ignore")

    jwt_secret_key: str
    jwt_lifetime_seconds: int = 3600
    session_max_seconds: int = 60 * 60 * 8
    service_token_lifetime_days: int = Field(default=365, gt=0)
    oidc_callback_url: str = "http://localhost:9090/security/callback"
    keycloak_server_url: str = "http://localhost:8080"
    keycloak_realm_name: str = "Moira"
    keycloak_client_id: str = "moira-backend"
    keycloak_client_secret: str = "moira-dev-secret"
    frontend_url: str = "http://localhost:5173/"
    database_url: str = "sqlite:var/database.db"
    audit_log_path: str = "var/audit.log"
    unit_deletion_enabled: bool = False

    @field_validator("jwt_secret_key")
    @classmethod
    def _check_jwt_secret_key(cls, value: str) -> str:
        if len(value.encode()) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 bytes")
        return value


class PydanticSettingsService(SettingsService):
    def __init__(self, *, env_file: str | Path | None = ".env"):
        self.settings = _Settings(_env_file=env_file)

    @overload
    def get(self, env: BooleanSetting) -> bool: ...

    @overload
    def get(self, env: IntegerSetting) -> int: ...

    @overload
    def get(self, env: StringSetting) -> str: ...

    @overload
    def get(self, env: str) -> str | int | bool: ...

    def get(self, env: str) -> str | int | bool:
        field = env.lower()
        if field not in type(self.settings).model_fields:
            raise KeyError(env)
        return getattr(self.settings, field)
