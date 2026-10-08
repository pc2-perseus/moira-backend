from fastapi import HTTPException, Request, Response
from jwt import InvalidTokenError
from pydantic import BaseModel

from moira.features.security.jwt import (
    COOKIE_JWT_NAME,
    decode_jwt,
    renew_jwt,
    set_jwt_cookie,
)


class User(BaseModel):
    name: str
    email: str
    nbs: str
    betreiberstandorte: list[str] | None


def get_current_user(request: Request, response: Response) -> User:
    jwt_cookie = request.cookies.get(COOKIE_JWT_NAME)
    if jwt_cookie:
        try:
            payload = decode_jwt(jwt_cookie)

            renewed_token = renew_jwt(payload)

            # if is set the token can be renewed
            if renewed_token:
                set_jwt_cookie(response, renewed_token)

            return User(
                name=payload.name,
                email=payload.email,
                nbs=payload.nbs,
                betreiberstandorte=payload.betreiberstandort,
            )
        except InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")

    else:
        raise HTTPException(status_code=401, detail="User not authorized")
