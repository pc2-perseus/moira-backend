from datetime import UTC, datetime, timedelta

import jwt
from pydantic import BaseModel

from moira.internal.settings import Settings

ALGORITHM = "HS256"
COOKIE_JWT_NAME = "jwt_data"


class TokenPayload(BaseModel):
    iss: str = "moira"
    sub: str
    iat: datetime
    exp: datetime
    name: str
    email: str
    nbs: str
    betreiberstandort: list[str] | None = None


def create_token(
    sub: str, name: str, email: str, nbs: str, betreiberstandort: list[str]
) -> str:
    now = datetime.now(UTC)
    expired = now + timedelta(seconds=Settings().jwt_lifetime_seconds)
    payload = TokenPayload(
        sub=sub,
        iat=now,
        exp=expired,
        name=name,
        email=email,
        nbs=nbs,
        betreiberstandort=betreiberstandort,
    )
    token = jwt.encode(
        payload.model_dump(), Settings().jwt_secret_key, algorithm=ALGORITHM
    )
    return token


def decode_token(token: str) -> TokenPayload:
    payload = jwt.decode(
        token,
        Settings().jwt_secret_key,
        algorithms=["HS256"],
        issuer="moira",
        options={"require": ["exp", "iat", "sub"]},
    )
    return TokenPayload(**payload)
