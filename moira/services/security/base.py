from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from moira.schemas import User


@dataclass(frozen=True)
class CredentialRenewal:
    credential: str
    expires_at: datetime


@dataclass(frozen=True)
class AuthResult:
    user: User
    renewal: CredentialRenewal | None = None


class Security(ABC):
    @abstractmethod
    def get_user(self) -> User:
        """Authenticate the current request, raising UnauthorizedError on failure."""

    def get_renewal(self) -> CredentialRenewal | None:
        """Return pending credential renewal without triggering authentication."""
        return None
