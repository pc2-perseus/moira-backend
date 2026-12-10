from datetime import timedelta

from moira.schemas import User
from tests.services.jwt.helper import (
    _create_jwt,
    _get_me,
    _lifetime,
    _now,
    _renewed_cookie,
    _session_max,
    create_jwt,
    decode_jwt,
)


def test_me_returns_user(client):
    response = _get_me(client, _create_jwt(_now()))

    assert response.status_code == 200
    assert response.json() == {
        "user": {
            "name": "Stella Selfkant",
            "email": "staff-selfkant@example.com",
            "nbs_access": {"01": ["01", "02"]},
            "authorized_group_ids": {},
            "betreiberstandort": None,
        }
    }


def test_current_user_can_be_injected_without_credentials(client, container):
    user = User(name="Injected user", email="injected@example.com", nbs_access={})
    with container.services.current_user.override(user):
        response = client.get("/security/me")

    assert response.status_code == 200
    assert response.json() == {"user": user.model_dump(mode="json")}
    assert client.get("/security/me").status_code == 401


def test_current_user_is_isolated_between_requests(client):
    for name in ("First user", "Second user"):
        token = create_jwt(sub=name, name=name, email="user@example.com", nbs_access={})
        response = client.get(
            "/security/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 200
        assert response.json()["user"]["name"] == name

    assert client.get("/security/me").status_code == 401


def test_me_does_not_renew_fresh_token(client):
    response = _get_me(client, _create_jwt(_now()))

    assert response.status_code == 200
    assert "set-cookie" not in response.headers


def test_me_renews_token_in_second_half_of_lifetime(client):
    now = _now()
    token = _create_jwt(now - _lifetime() / 2 - timedelta(seconds=5))
    old = decode_jwt(token)

    response = _get_me(client, token)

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


def test_me_does_not_renew_after_session_end(client):
    now = _now()
    token = _create_jwt(now, auth_time=now - _session_max() - timedelta(minutes=5))

    response = _get_me(client, token)

    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_me_rejects_expired_token(client):
    response = _get_me(client, _create_jwt(_now() - _lifetime() - timedelta(minutes=5)))

    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_me_rejects_missing_cookie(client):
    assert _get_me(client, None).status_code == 401


def test_me_rejects_invalid_token(client):
    assert _get_me(client, "not-a-token").status_code == 401


def test_me_returns_and_renews_authorized_group_ids(client):
    token = create_jwt(
        sub="pi",
        name="Pia Selfkant",
        email="pi@example.com",
        nbs_access={"01": ["01"]},
        authorized_group_ids={"01": ["123123"]},
        now=_now() - _lifetime() / 2 - timedelta(seconds=5),
    )

    response = _get_me(client, token)

    assert response.status_code == 200
    assert response.json()["user"]["authorized_group_ids"] == {"01": ["123123"]}
    renewed, _ = _renewed_cookie(response)
    assert renewed.authorized_group_ids == {"01": ["123123"]}
