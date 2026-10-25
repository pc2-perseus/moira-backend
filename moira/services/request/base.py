from abc import ABC, abstractmethod

from starlette.requests import Request


class RequestService(ABC):
    @abstractmethod
    def set(self, request: Request | None) -> None:
        """Bind the current request, or clear it with None."""

    @abstractmethod
    def get(self) -> Request:
        """Return the current request, or raise outside an active HTTP request."""
