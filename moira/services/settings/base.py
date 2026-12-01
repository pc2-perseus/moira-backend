from abc import ABC, abstractmethod
from typing import Literal, overload

type BooleanSetting = Literal["UNIT_DELETION_ENABLED"]
type IntegerSetting = Literal[
    "JWT_LIFETIME_SECONDS", "SESSION_MAX_SECONDS", "SERVICE_TOKEN_LIFETIME_DAYS"
]
type StringSetting = Literal[
    "JWT_SECRET_KEY",
    "OIDC_CALLBACK_URL",
    "KEYCLOAK_SERVER_URL",
    "KEYCLOAK_REALM_NAME",
    "KEYCLOAK_CLIENT_ID",
    "KEYCLOAK_CLIENT_SECRET",
    "FRONTEND_URL",
    "DATABASE_URL",
    "AUDIT_LOG_PATH",
]


class SettingsService(ABC):
    @overload
    def get(self, env: BooleanSetting) -> bool: ...

    @overload
    def get(self, env: IntegerSetting) -> int: ...

    @overload
    def get(self, env: StringSetting) -> str: ...

    @overload
    def get(self, env: str) -> str | int | bool: ...

    @abstractmethod
    def get(self, env: str) -> str | int | bool:
        """Return a validated value by uppercase environment name, or raise KeyError."""
