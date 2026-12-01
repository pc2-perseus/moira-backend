from datetime import datetime

from fastapi import Response

from moira.services.oidc import OIDC_TRANSACTION_MAX_AGE
from moira.services.security.jwt import COOKIE_JWT_NAME

COOKIE_OIDC_NAME = "oidc_data"
COOKIE_OIDC_MAX_AGE = OIDC_TRANSACTION_MAX_AGE


def set_jwt_cookie(response: Response, token: str, expires: datetime) -> None:
    response.set_cookie(
        key=COOKIE_JWT_NAME,
        value=token,
        expires=expires,
        httponly=True,
        samesite="lax",
        secure=True,
        path="/",
    )


def remove_jwt_cookie(response: Response) -> None:
    response.delete_cookie(key=COOKIE_JWT_NAME, path="/")
