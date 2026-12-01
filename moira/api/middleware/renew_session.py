from datetime import datetime

from jwt import InvalidTokenError
from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from moira.api.cookie import set_jwt_cookie
from moira.container import Container
from moira.services import JWTService
from moira.services.security.jwt import COOKIE_JWT_NAME


class RenewSessionMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        container: Container = scope["app"].state.container
        container.services.security.reset()
        try:
            # Initialize here so worker threads share the request's security instance.
            container.services.security()

            async def send_response(message: Message) -> None:
                if message["type"] == "http.response.start" and message["status"] < 400:
                    headers = MutableHeaders(scope=message)
                    if not any(
                        value.startswith(f"{COOKIE_JWT_NAME}=")
                        for value in headers.getlist("set-cookie")
                    ):
                        renewal = self._get_renewal(
                            request=container.services.current_request(),
                            jwt_service=container.services.jwt(),
                        )
                        if renewal is not None:
                            token, expires = renewal
                            response = Response()
                            set_jwt_cookie(
                                response=response,
                                token=token,
                                expires=expires,
                            )
                            headers.append("set-cookie", response.headers["set-cookie"])
                await send(message)

            await self.app(scope, receive, send_response)
        finally:
            container.services.security.reset()

    def _get_renewal(
        self, request: Request, jwt_service: JWTService
    ) -> tuple[str, datetime] | None:
        if "Authorization" in request.headers:
            return None
        credential = request.cookies.get(COOKIE_JWT_NAME)
        if not credential:
            return None
        try:
            payload = jwt_service.decode_jwt(token=credential)
            renewed = jwt_service.renew_jwt(payload=payload)
            if renewed:
                return renewed, jwt_service.decode_jwt(token=renewed).exp
        except InvalidTokenError:
            return None
        return None
