import pytest
from starlette.requests import Request

from moira.core.exceptions import UnauthorizedError
from tests.services.jwt.helper import create_jwt


def test_user_contains_identity_and_grants(container):
    token = create_jwt(
        sub="test",
        name="Service",
        email="service@example.com",
        nbs_access={"01": ["02"]},
    )
    container.services.request().set(
        request=Request(
            {
                "type": "http",
                "headers": [(b"authorization", f"Bearer {token}".encode())],
            }
        )
    )

    user = container.services.security().get_user()

    assert container.services.current_request() is container.services.security().request
    assert container.services.current_user() is user
    assert user.name == "Service"
    assert user.email == "service@example.com"
    assert user.nbs_access == {"01": ["02"]}


@pytest.mark.parametrize("authorization", [None, "", "Bearer moira_wrong"])
def test_user_rejects_missing_and_invalid_token(container, authorization):
    container.services.request().set(
        request=Request(
            {
                "type": "http",
                "headers": [(b"authorization", authorization.encode())]
                if authorization is not None
                else [],
            }
        )
    )
    with pytest.raises(UnauthorizedError):
        container.services.security().get_user()


def test_request_override_reaches_security_and_current_user(container):
    token = create_jwt(
        sub="override",
        name="Override user",
        email="override@example.com",
        nbs_access={},
    )
    request = Request(
        {
            "type": "http",
            "headers": [(b"authorization", f"Bearer {token}".encode())],
        }
    )
    with container.services.current_request.override(request):
        assert container.services.security().request is request
        assert container.services.current_user().name == "Override user"
