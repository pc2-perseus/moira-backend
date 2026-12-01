import pytest

from moira.services.settings.pydantic import PydanticSettingsService


@pytest.fixture(autouse=True)
def secret(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 32)
    monkeypatch.delenv("UNIT_DELETION_ENABLED", raising=False)


def test_unit_deletion_is_disabled_by_default():
    settings = PydanticSettingsService(env_file=None)
    assert settings.get(env="UNIT_DELETION_ENABLED") is False


@pytest.mark.parametrize(("raw", "expected"), [("true", True), ("false", False)])
def test_unit_deletion_is_read_from_the_environment(monkeypatch, raw, expected):
    monkeypatch.setenv("UNIT_DELETION_ENABLED", raw)
    settings = PydanticSettingsService(env_file=None)
    assert settings.get(env="UNIT_DELETION_ENABLED") is expected
