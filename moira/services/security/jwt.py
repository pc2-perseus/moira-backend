from jwt import InvalidTokenError

from moira.core.exceptions import UnauthorizedError
from moira.schemas import User
from moira.services import JWTService, RequestService, Security

COOKIE_JWT_NAME = "jwt_data"


class JwtSecurity(Security):
    def __init__(self, jwt_service: JWTService, request_service: RequestService):
        self.jwt_service = jwt_service
        self.request_service = request_service
        self._user: User | None = None

    def get_user(self) -> User:
        if self._user is None:
            self._user = self._authenticate()

        assert self._user is not None

        return self._user

    def _authenticate(self) -> User:
        request = self.request_service.get()

        authorization = request.headers.get("Authorization")
        if authorization is not None:
            scheme, _, credential = authorization.partition(" ")
            credential = credential.strip()
            if scheme.lower() != "bearer" or not credential:
                raise UnauthorizedError("Invalid Authorization header")
        else:
            credential = request.cookies.get(COOKIE_JWT_NAME)

        if not credential:
            raise UnauthorizedError("Not authorized")

        try:
            payload = self.jwt_service.decode_jwt(token=credential)
        except InvalidTokenError as error:
            raise UnauthorizedError("Invalid token") from error

        return User(
            name=payload.name, email=payload.email, nbs_access=payload.nbs_access
        )
