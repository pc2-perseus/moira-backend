from starlette.datastructures import MutableHeaders
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from moira.api.cookie import set_jwt_cookie
from moira.container import Container
from moira.services.security.jwt import COOKIE_JWT_NAME


class RenewSessionMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        container: Container = scope["app"].state.container
        container.security.reset()
        try:
            security = container.security()

            async def send_response(message: Message) -> None:
                if message["type"] == "http.response.start" and message["status"] < 400:
                    renewal = security.get_renewal()
                    headers = MutableHeaders(scope=message)
                    if renewal is not None and not any(
                        value.startswith(f"{COOKIE_JWT_NAME}=")
                        for value in headers.getlist("set-cookie")
                    ):
                        response = Response()
                        set_jwt_cookie(
                            response=response,
                            token=renewal.credential,
                            expires=renewal.expires_at,
                        )
                        headers.append("set-cookie", response.headers["set-cookie"])
                await send(message)

            await self.app(scope, receive, send_response)
        finally:
            container.security.reset()
