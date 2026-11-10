from starlette.requests import ClientDisconnect, Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from moira.container import Container


class RequestMiddleware:
    """Middleware that initializes the request store for each HTTP request."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        container: Container = scope["app"].state.container
        container.services.request_store.reset()
        request = Request(scope, receive=receive, send=send)
        request_store = None
        try:
            request_store = container.services.request_store()
            request_store.set(request=request)
            try:
                body = await request.body()
            except ClientDisconnect:
                return

            body_replayed = False

            async def replay_receive() -> Message:
                nonlocal body_replayed
                if not body_replayed:
                    body_replayed = True
                    return {"type": "http.request", "body": body, "more_body": False}
                return await receive()

            await self.app(scope, replay_receive, send)
        finally:
            if request_store is not None:
                request_store.set(request=None)
            container.services.request_store.reset()
            await request.close()
