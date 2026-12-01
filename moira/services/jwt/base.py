from abc import ABC, abstractmethod
from datetime import datetime

from moira.schemas import Token


class JWTService(ABC):
    @abstractmethod
    def create_jwt(self, token: Token) -> str:
        pass

    @abstractmethod
    def decode_jwt(self, token: str) -> Token:
        pass

    @abstractmethod
    def renew_jwt(self, payload: Token, now: datetime | None = None) -> str | None:
        pass
