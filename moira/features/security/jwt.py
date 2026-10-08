from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Response
from pydantic import BaseModel

from moira.internal.settings import Settings

ALGORITHM = "HS256"
COOKIE_JWT_NAME = "jwt_data"


class TokenPayload(BaseModel):
    iss: str = "moira"
    sub: str
    iat: datetime
    exp: datetime
    auth_time: int  # when did the user first login?
    name: str
    email: str
    nbs: str
    betreiberstandort: list[str] | None = None


def create_jwt(
    sub: str,
    name: str,
    email: str,
    nbs: str,
    betreiberstandort: list[str],
    auth_time: datetime | None = None,
    now: datetime | None = None,
) -> str:
    # now can be passed to create a token for another point in time, e.g. in tests
    now = now or datetime.now(UTC)

    auth_time = auth_time or now

    # Compute expired as the earlier of now + lifetime and auth_time + session_max_seconds
    expired = min(
        now + timedelta(seconds=Settings().jwt_lifetime_seconds),
        auth_time + timedelta(seconds=Settings().session_max_seconds),
    )

    payload = TokenPayload(
        sub=sub,
        iat=now,
        exp=expired,
        auth_time=int(auth_time.timestamp()),
        name=name,
        email=email,
        nbs=nbs,
        betreiberstandort=betreiberstandort,
    )
    token = jwt.encode(
        payload.model_dump(), Settings().jwt_secret_key, algorithm=ALGORITHM
    )
    return token


def decode_jwt(token: str) -> TokenPayload:
    payload = jwt.decode(
        token,
        Settings().jwt_secret_key,
        algorithms=["HS256"],
        issuer="moira",
        options={"require": ["exp", "iat", "sub"]},
    )
    return TokenPayload(**payload)


def renew_jwt(payload: TokenPayload, now: datetime | None = None) -> str | None:
    settings = Settings()
    now = now or datetime.now(UTC)
    auth_time = datetime.fromtimestamp(payload.auth_time, UTC)
    session_end = auth_time + timedelta(seconds=settings.session_max_seconds)

    # the token already runs until the hard cap, a new one could not live longer
    if payload.exp >= session_end:
        return None

    # still in the first half of its lifetime
    if now - payload.iat < timedelta(seconds=settings.jwt_lifetime_seconds / 2):
        return None

    return create_jwt(
        sub=payload.sub,
        name=payload.name,
        email=payload.email,
        nbs=payload.nbs,
        betreiberstandort=payload.betreiberstandort or [],
        auth_time=auth_time,
        now=now,
    )


def set_jwt_cookie(response: Response, token: str):
    response.set_cookie(
        key=COOKIE_JWT_NAME,
        value=token,
        expires=decode_jwt(
            token
        ).exp,  # expiration of token and cookie should be the same
        httponly=True,
        samesite="lax",
        secure=True,
        path="/",
    )


def remove_jwt_cookie(response: Response):
    response.delete_cookie(key=COOKIE_JWT_NAME, path="/")
