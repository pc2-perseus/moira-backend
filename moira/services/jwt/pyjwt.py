from datetime import UTC, datetime, timedelta

import jwt
from pydantic import ValidationError

from moira.schemas import Token
from moira.services import JWTService, SettingsService

ALGORITHM = "HS256"


class PyJWTService(JWTService):
    def __init__(self, settings: SettingsService):
        self.settings = settings

    def create_jwt(self, token: Token) -> str:
        claims = token.model_dump(exclude_none=True)
        if token.renew_until is not None:
            claims["exp"] = min(token.exp, token.renew_until)
            claims["renew_until"] = int(token.renew_until.timestamp())
        return jwt.encode(
            claims,
            self.settings.get(env="JWT_SECRET_KEY"),
            algorithm=ALGORITHM,
        )

    def decode_jwt(self, token: str) -> Token:
        payload = jwt.decode(
            token,
            self.settings.get(env="JWT_SECRET_KEY"),
            algorithms=[ALGORITHM],
            issuer="moira",
            options={"require": ["iss", "exp", "iat", "sub", "authorized_group_ids"]},
        )
        try:
            return Token.model_validate(payload)
        except ValidationError as error:
            raise jwt.InvalidTokenError("Invalid token claims") from error

    def renew_jwt(self, payload: Token, now: datetime | None = None) -> str | None:
        now = now or datetime.now(UTC)
        if (
            payload.renew_until is None
            or payload.exp >= payload.renew_until
            or now >= payload.exp
        ):
            return None
        lifetime = timedelta(seconds=self.settings.get(env="JWT_LIFETIME_SECONDS"))
        if now - payload.iat < lifetime / 2:
            return None
        return self.create_jwt(
            token=payload.model_copy(
                update={
                    "iat": now,
                    "exp": min(now + lifetime, payload.renew_until),
                }
            )
        )
