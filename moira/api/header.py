from fastapi.security import APIKeyCookie, HTTPBearer

from moira.core.cookie import COOKIE_JWT_NAME

jwt_bearer = HTTPBearer(
    scheme_name="JWTBearer",
    bearerFormat="JWT",
    description="Moira JWT with identity and NBS grants.",
    auto_error=False,
)
jwt_cookie = APIKeyCookie(
    name=COOKIE_JWT_NAME,
    scheme_name="JWTCookie",
    description="Moira JWT supplied by the browser.",
    auto_error=False,
)
