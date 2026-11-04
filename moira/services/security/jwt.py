from jwt import InvalidTokenError
from starlette.requests import Request

from moira.core.exceptions import UnauthorizedError
from moira.schemas import User
from moira.services import JWTService, Security

COOKIE_JWT_NAME = "jwt_data"


class JwtSecurity(Security):
    def __init__(self, jwt_service: JWTService, request: Request):
        self.jwt_service = jwt_service
        self.request = request
        self._user: User | None = None

    def get_user(self) -> User:
        if self._user is None:
            self._user = self._authenticate()

        assert self._user is not None

        return self._user

    def _authenticate(self) -> User:
        authorization = self.request.headers.get("Authorization")
        if authorization is not None:
            scheme, _, credential = authorization.partition(" ")
            credential = credential.strip()
            if scheme.lower() != "bearer" or not credential:
                raise UnauthorizedError("Invalid Authorization header")
        else:
            credential = self.request.cookies.get(COOKIE_JWT_NAME)

        if not credential:
            raise UnauthorizedError("Not authorized")

        try:
            payload = self.jwt_service.decode_jwt(token=credential)
        except InvalidTokenError as error:
            raise UnauthorizedError("Invalid token") from error

        return User(
            name=payload.name,
            email=payload.email,
            nbs_access=payload.nbs_access,
            authorised_project_ids=payload.authorised_project_ids,
            betreiberstandort=payload.betreiberstandort,
        )
