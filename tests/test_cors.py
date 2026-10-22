from urllib.parse import urlsplit

from fastapi.testclient import TestClient

from moira.features.security.jwt import COOKIE_JWT_NAME, create_jwt
from moira.internal.settings import Settings
from moira.main import app

client = TestClient(app)
frontend_url = urlsplit(Settings().frontend_url)
frontend_origin = f"{frontend_url.scheme}://{frontend_url.netloc}"


def test_unauthenticated_me_allows_frontend_to_read_response():
    response = client.get("/security/me", headers={"Origin": frontend_origin})

    assert response.status_code == 401
    assert response.headers["access-control-allow-origin"] == frontend_origin
    assert response.headers["access-control-allow-credentials"] == "true"


def test_authenticated_me_allows_frontend_to_read_response():
    token = create_jwt(
        sub="user-id",
        name="Stella Siegen",
        email="stella@example.com",
        nbs_access={"01": ["01"]},
    )
    response = client.get(
        "/security/me",
        headers={"Origin": frontend_origin, "Cookie": f"{COOKIE_JWT_NAME}={token}"},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == frontend_origin
    assert response.headers["access-control-allow-credentials"] == "true"


def test_frontend_preflight_allows_credentialed_requests():
    response = client.options(
        "/org-unit",
        headers={
            "Origin": frontend_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == frontend_origin
    assert response.headers["access-control-allow-credentials"] == "true"
    assert "POST" in response.headers["access-control-allow-methods"]


def test_other_origins_are_not_allowed():
    response = client.get(
        "/security/me", headers={"Origin": "https://untrusted.example"}
    )

    assert response.status_code == 401
    assert "access-control-allow-origin" not in response.headers
