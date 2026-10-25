from starlette.requests import Request

from moira.services import RequestService


class StarletteRequestService(RequestService):
    def __init__(self):
        self._request: Request | None = None

    def set(self, request: Request | None) -> None:
        self._request = request

    def get(self) -> Request:
        if self._request is None:
            raise RuntimeError("No active HTTP request")
        return self._request
