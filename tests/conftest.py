import pytest


@pytest.fixture(autouse=True)
def jwt_secret_key(monkeypatch):
    # do not depend on the environment of the machine running the tests
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-32-bytes")
