from http.cookies import SimpleCookie
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from moira.features.security.jwt import COOKIE_JWT_NAME, create_jwt
from moira.features.security.keycloak_service import KeycloakService
from moira.features.security.router import generate_keycloak_service
from moira.main import app


@pytest.fixture
def keycloak():
    service = KeycloakService(
        server_url="http://keycloak.test",
        realm_name="Moira",
        client_id="moira-backend",
        client_secret="test-secret",
    )
    service._keycloak_openid = Mock()
    service._keycloak_openid.well_known.return_value = {
        "end_session_endpoint": "http://keycloak.test/realms/Moira/protocol/openid-connect/logout"
    }
    return service


@pytest.mark.parametrize("id_token", ["", "token+with/reserved=characters&"])
def test_logout_url_encodes_parameters(keycloak, id_token):
    frontend = "https://moira.test/workspace?filter=A&B=two words#selection"
    location = keycloak.get_logout_url(frontend, id_token)
    query = parse_qs(urlsplit(location).query)

    assert query == {
        "client_id": ["moira-backend"],
        "post_logout_redirect_uri": [frontend],
        **({"id_token_hint": [id_token]} if id_token else {}),
    }


@pytest.mark.parametrize("method", ["get", "post"])
def test_logout_redirects_and_removes_session_cookie(keycloak, monkeypatch, method):
    frontend = "https://moira.test/workspace?filter=A&B=two words"
    monkeypatch.setenv("FRONTEND_URL", frontend)
    app.dependency_overrides[generate_keycloak_service] = lambda: keycloak
    try:
        with TestClient(app, base_url="https://backend.test") as client:
            client.cookies.set(
                COOKIE_JWT_NAME,
                create_jwt(
                    sub="user-id",
                    name="Stella Siegen",
                    email="stella@example.com",
                    nbs_access={"01": ["01"]},
                ),
                domain="backend.test",
                path="/",
            )
            assert client.get("/security/me").status_code == 200

            response = client.request(
                method, "/security/logout", follow_redirects=False
            )

            assert response.status_code == 303
            location = urlsplit(response.headers["location"])
            assert location.netloc == "keycloak.test"
            assert parse_qs(location.query) == {
                "client_id": ["moira-backend"],
                "post_logout_redirect_uri": [frontend],
            }
            cookies = SimpleCookie(response.headers["set-cookie"])
            assert cookies[COOKIE_JWT_NAME]["max-age"] == "0"
            assert cookies[COOKIE_JWT_NAME]["path"] == "/"
            assert client.get("/security/me").status_code == 401
    finally:
        app.dependency_overrides.pop(generate_keycloak_service, None)
