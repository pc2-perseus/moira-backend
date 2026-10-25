from dependency_injector.providers import ContextLocalResource
from sqlmodel import Session
from starlette.types import ASGIApp, Receive, Scope, Send


class DatabaseMiddleware:
    def __init__(self, app: ASGIApp, session: ContextLocalResource[Session]):
        self.app = app
        self.session = session

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        # Initialize in the ASGI task so FastAPI's worker threads inherit the
        # same resource through contextvars for the whole request.
        self.session.init()
        try:
            await self.app(scope, receive, send)
        finally:
            self.session.shutdown()
