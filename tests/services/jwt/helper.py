"""Token helpers for API tests, using an explicitly configured signing service."""

from datetime import UTC, datetime, timedelta

from moira.schemas import Token
from moira.services.jwt.pyjwt import PyJWTService
from moira.services.security.jwt import COOKIE_JWT_NAME
from tests.services.settings.helper import (
    JWT_LIFETIME_SECONDS,
    SESSION_MAX_SECONDS,
    StaticSettingsService,
)

jwt_service = PyJWTService(settings=StaticSettingsService())
decode_jwt = jwt_service.decode_jwt
renew_jwt = jwt_service.renew_jwt


def create_jwt(
    sub: str,
    name: str,
    email: str,
    nbs_access: dict[str, list[str]],
    auth_time: datetime | None = None,
    now: datetime | None = None,
    betreiberstandort: str | None = None,
    authorised_project_ids: dict[str, list[str]] | None = None,
) -> str:
    now = now or _now()
    auth_time = auth_time or now
    return jwt_service.create_jwt(
        token=Token(
            sub=sub,
            name=name,
            email=email,
            nbs_access=nbs_access,
            authorised_project_ids=authorised_project_ids or {},
            betreiberstandort=betreiberstandort,
            iat=now,
            exp=now + _lifetime(),
            auth_time=int(auth_time.timestamp()),
            renew_until=auth_time + _session_max(),
        )
    )


def multi_nbs_headers(access):
    token = create_jwt(
        sub="multi-user", name="Multi NBS", email="multi@example.com", nbs_access=access
    )
    return {"Cookie": f"{COOKIE_JWT_NAME}={token}"}


def _lifetime() -> timedelta:
    return timedelta(seconds=JWT_LIFETIME_SECONDS)


def _session_max() -> timedelta:
    return timedelta(seconds=SESSION_MAX_SECONDS)


def _now() -> datetime:
    # tokens only store full seconds
    return datetime.now(UTC).replace(microsecond=0)


def _create_jwt(now: datetime, auth_time: datetime | None = None) -> str:
    return create_jwt(
        sub="user-id",
        name="Stella Siegen",
        email="staff-siegen@example.com",
        nbs_access={"01": ["01", "02"]},
        auth_time=auth_time,
        now=now,
    )


def _get_me(client, token: str | None):
    headers = {"Cookie": f"{COOKIE_JWT_NAME}={token}"} if token else {}
    return client.get("/security/me", headers=headers)


def _renewed_cookie(response) -> tuple[Token, str]:
    set_cookie = response.headers["set-cookie"]
    token = set_cookie.split(f"{COOKIE_JWT_NAME}=")[1].split(";")[0]
    return decode_jwt(token), set_cookie
