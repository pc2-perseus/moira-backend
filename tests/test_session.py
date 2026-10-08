from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from moira.features.security.jwt import (
    ALGORITHM,
    COOKIE_JWT_NAME,
    TokenPayload,
    create_jwt,
    decode_jwt,
    renew_jwt,
)
from moira.internal.settings import Settings
from moira.main import app

client = TestClient(app)


def _lifetime() -> timedelta:
    return timedelta(seconds=Settings().jwt_lifetime_seconds)


def _session_max() -> timedelta:
    return timedelta(seconds=Settings().session_max_seconds)


def _now() -> datetime:
    # tokens only store full seconds
    return datetime.now(UTC).replace(microsecond=0)


def _create_jwt(now: datetime, auth_time: datetime | None = None) -> str:
    return create_jwt(
        sub="user-id",
        name="Stella Siegen",
        email="staff-siegen@example.com",
        nbs="01",
        betreiberstandort=["01", "02"],
        auth_time=auth_time,
        now=now,
    )


def _get_me(token: str | None):
    headers = {"Cookie": f"{COOKIE_JWT_NAME}={token}"} if token else {}
    return client.get("/security/me", headers=headers)


def _renewed_cookie(response) -> tuple[TokenPayload, str]:
    set_cookie = response.headers["set-cookie"]
    token = set_cookie.split(f"{COOKIE_JWT_NAME}=")[1].split(";")[0]
    return decode_jwt(token), set_cookie


### create_jwt and decode_jwt
def test_create_and_decode_jwt():
    now = _now()

    payload = decode_jwt(_create_jwt(now))

    assert payload.iss == "moira"
    assert payload.sub == "user-id"
    assert payload.name == "Stella Siegen"
    assert payload.email == "staff-siegen@example.com"
    assert payload.nbs == "01"
    assert payload.betreiberstandort == ["01", "02"]
    assert payload.iat == now
    assert payload.exp == now + _lifetime()
    assert payload.auth_time == int(now.timestamp())


def test_create_jwt_caps_expiration_at_session_end():
    now = _now()
    # the session ends in 60 seconds
    auth_time = now - _session_max() + timedelta(seconds=60)

    payload = decode_jwt(_create_jwt(now, auth_time=auth_time))

    assert payload.exp == now + timedelta(seconds=60)
    assert payload.auth_time == int(auth_time.timestamp())


def test_decode_jwt_rejects_expired_token():
    token = _create_jwt(_now() - _lifetime() - timedelta(minutes=5))

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_jwt(token)


def test_decode_jwt_rejects_token_after_session_end():
    now = _now()
    token = _create_jwt(now, auth_time=now - _session_max() - timedelta(minutes=5))

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_jwt(token)


def test_decode_jwt_rejects_wrong_secret():
    payload = decode_jwt(_create_jwt(_now()))
    token = jwt.encode(
        payload.model_dump(), "another-secret-key-with-32-bytes!!", algorithm=ALGORITHM
    )

    with pytest.raises(jwt.InvalidSignatureError):
        decode_jwt(token)


def test_decode_jwt_rejects_wrong_issuer():
    payload = decode_jwt(_create_jwt(_now()))
    payload.iss = "someone-else"
    token = jwt.encode(
        payload.model_dump(), Settings().jwt_secret_key, algorithm=ALGORITHM
    )

    with pytest.raises(jwt.InvalidIssuerError):
        decode_jwt(token)


### renew_jwt
def test_renew_jwt_not_in_first_half_of_lifetime():
    now = _now()
    payload = decode_jwt(_create_jwt(now))

    assert renew_jwt(payload, now=now + _lifetime() / 2 - timedelta(seconds=1)) is None


def test_renew_jwt_in_second_half_of_lifetime():
    now = _now()
    payload = decode_jwt(_create_jwt(now - _lifetime() / 2))

    token = renew_jwt(payload, now=now)

    assert token is not None
    renewed = decode_jwt(token)
    assert renewed.iat == now
    assert renewed.exp == now + _lifetime()
    # the login time does not move
    assert renewed.auth_time == payload.auth_time
    # everything else is copied
    excluded = {"iat", "exp"}
    assert renewed.model_dump(exclude=excluded) == payload.model_dump(exclude=excluded)


def test_renew_jwt_caps_expiration_at_session_end():
    now = _now()
    session_end = now + _lifetime() * 3 / 4
    # in the second half of its lifetime, the session ends before a full new lifetime
    payload = decode_jwt(
        _create_jwt(
            now - _lifetime() / 2 - timedelta(seconds=1),
            auth_time=session_end - _session_max(),
        )
    )
    assert payload.exp < session_end

    token = renew_jwt(payload, now=now)

    assert token is not None
    assert decode_jwt(token).exp == session_end


def test_renew_jwt_not_when_token_runs_until_session_end():
    now = _now()
    session_end = now + _lifetime() / 4
    payload = decode_jwt(
        _create_jwt(
            now - _lifetime() / 2 - timedelta(seconds=1),
            auth_time=session_end - _session_max(),
        )
    )
    assert payload.exp == session_end

    assert renew_jwt(payload, now=now) is None


### sliding session in the API
def test_me_returns_user():
    response = _get_me(_create_jwt(_now()))

    assert response.status_code == 200
    assert response.json() == {
        "name": "Stella Siegen",
        "email": "staff-siegen@example.com",
        "nbs": "01",
        "betreiberstandorte": ["01", "02"],
    }


def test_me_does_not_renew_fresh_token():
    response = _get_me(_create_jwt(_now()))

    assert response.status_code == 200
    assert "set-cookie" not in response.headers


def test_me_renews_token_in_second_half_of_lifetime():
    now = _now()
    token = _create_jwt(now - _lifetime() / 2 - timedelta(seconds=5))
    old = decode_jwt(token)

    response = _get_me(token)

    assert response.status_code == 200
    renewed, set_cookie = _renewed_cookie(response)
    assert renewed.exp > old.exp
    assert renewed.auth_time == old.auth_time
    assert renewed.sub == old.sub

    # the cookie is protected and ends together with the token
    attributes = [attribute.strip().lower() for attribute in set_cookie.split(";")]
    assert "httponly" in attributes
    assert "secure" in attributes
    assert "samesite=lax" in attributes
    assert "path=/" in attributes
    expires = renewed.exp.strftime("%a, %d %b %Y %H:%M:%S GMT").lower()
    assert f"expires={expires}" in attributes


def test_me_does_not_renew_after_session_end():
    now = _now()
    token = _create_jwt(now, auth_time=now - _session_max() - timedelta(minutes=5))

    response = _get_me(token)

    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_me_rejects_expired_token():
    response = _get_me(_create_jwt(_now() - _lifetime() - timedelta(minutes=5)))

    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_me_rejects_missing_cookie():
    assert _get_me(None).status_code == 401


def test_me_rejects_invalid_token():
    assert _get_me("not-a-token").status_code == 401
