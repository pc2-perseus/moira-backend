from abc import ABC, abstractmethod

from moira.schemas import User


class Security(ABC):
    @abstractmethod
    def get_user(self) -> User:
        """Authenticate the current request, raising UnauthorizedError on failure."""
