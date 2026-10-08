from fastapi import HTTPException, Request
from jwt import InvalidTokenError
from pydantic import BaseModel

from moira.features.security.jwt import COOKIE_JWT_NAME, decode_token


class User(BaseModel):
    name: str
    email: str
    nbs: str
    betreiberstandorte: list[str] | None


def get_current_user(request: Request) -> User:
    jwt_cookie = request.cookies.get(COOKIE_JWT_NAME)
    if jwt_cookie:
        try:
            payload = decode_token(jwt_cookie)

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
