from datetime import timedelta
from unittest.mock import patch

import jwt
import pytest

from moira.schemas import Token
from moira.services.jwt.pyjwt import ALGORITHM
from tests.services.jwt.helper import (
    _create_jwt,
    _lifetime,
    _now,
    _session_max,
    decode_jwt,
    renew_jwt,
)
from tests.services.settings.helper import TEST_SECRET


def test_create_and_decode_jwt():
    now = _now()

    payload = decode_jwt(_create_jwt(now))

    assert payload.iss == "moira"
    assert payload.sub == "user-id"
    assert payload.name == "Stella Selfkant"
    assert payload.email == "staff-selfkant@example.com"
    assert payload.nbs_access == {"01": ["01", "02"]}
    # an empty restriction map grants full access to the listed NBSs
    assert payload.authorized_group_ids == {}
    assert payload.iat == now
    assert payload.exp == now + _lifetime()
    assert payload.auth_time == int(now.timestamp())


def test_service_token_is_valid_for_one_year(container):
    service = container.services.jwt()
    now = _now()
    token = service.create_jwt(
        token=Token(
            sub="test",
            name="External service",
            email="service@example.com",
            nbs_access={"01": ["01"]},
            iat=now,
            exp=now + timedelta(days=365),
            auth_time=int(now.timestamp()),
        )
    )

    payload = service.decode_jwt(token=token)
    assert payload.sub == "test"
    assert payload.name == "External service"
    assert payload.email == "service@example.com"
    assert payload.nbs_access == {"01": ["01"]}
    assert payload.exp == now + timedelta(days=365)
    assert service.renew_jwt(payload=payload, now=now + timedelta(days=180)) is None

    with patch("jwt.api_jwt.datetime") as clock:
        clock.now.return_value = now + timedelta(days=365) - timedelta(seconds=1)
        assert service.decode_jwt(token=token) == payload
        clock.now.return_value = now + timedelta(days=365)
        with pytest.raises(jwt.ExpiredSignatureError):
            service.decode_jwt(token=token)


def test_unknown_service_tokens_are_invalid(container):
    with pytest.raises(jwt.InvalidTokenError):
        container.services.jwt().decode_jwt(token="moira_unknown")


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
        payload.model_dump(exclude={"renew_until"}),
        "another-secret-key-with-32-bytes!!",
        algorithm=ALGORITHM,
    )

    with pytest.raises(jwt.InvalidSignatureError):
        decode_jwt(token)


def test_decode_jwt_rejects_wrong_issuer():
    payload = decode_jwt(_create_jwt(_now()))
    payload.iss = "someone-else"
    token = jwt.encode(
        payload.model_dump(exclude={"renew_until"}), TEST_SECRET, algorithm=ALGORITHM
    )

    with pytest.raises(jwt.InvalidIssuerError):
        decode_jwt(token)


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


def test_authorized_group_ids_survive_encoding():
    from tests.services.jwt.helper import create_jwt

    token = create_jwt(
        sub="pi",
        name="Pia Selfkant",
        email="pi@example.com",
        nbs_access={"01": ["01"]},
        authorized_group_ids={"01": ["123123", "456456"]},
    )

    assert decode_jwt(token).authorized_group_ids == {"01": ["123123", "456456"]}
    claims = jwt.decode(token, TEST_SECRET, algorithms=[ALGORITHM])
    assert claims["authorized_group_ids"] == {"01": ["123123", "456456"]}
