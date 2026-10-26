from jwt import InvalidTokenError

from moira.core.cookie import COOKIE_JWT_NAME
from moira.core.exceptions import UnauthorizedError
from moira.schemas import User
from moira.services import JWTService, RequestService, Security
from moira.services.security import AuthResult, CredentialRenewal


class JwtSecurity(Security):
    def __init__(self, jwt_service: JWTService, request_service: RequestService):
        self.jwt_service = jwt_service
        self.request_service = request_service
        self._result: AuthResult | None = None

    def get_user(self) -> User:
        if self._result is None:
            self._result = self._authenticate()
        return self._result.user

    def get_renewal(self) -> CredentialRenewal | None:
        return self._result.renewal if self._result is not None else None

    def _authenticate(self) -> AuthResult:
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
            renewed = (
                self.jwt_service.renew_jwt(payload=payload)
                if authorization is None
                else None
            )
            renewal = (
                CredentialRenewal(
                    credential=renewed,
                    expires_at=self.jwt_service.decode_jwt(token=renewed).exp,
                )
                if renewed
                else None
            )
        except InvalidTokenError as error:
            raise UnauthorizedError("Invalid token") from error

        return AuthResult(
            user=User(
                name=payload.name, email=payload.email, nbs_access=payload.nbs_access
            ),
            renewal=renewal,
        )
