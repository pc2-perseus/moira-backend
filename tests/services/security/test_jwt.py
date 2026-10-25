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
    container.request_service().set(
        request=Request(
            {
                "type": "http",
                "headers": [(b"authorization", f"Bearer {token}".encode())],
            }
        )
    )

    user = container.security().get_user()

    assert user.name == "Service"
    assert user.email == "service@example.com"
    assert user.nbs_access == {"01": ["02"]}


@pytest.mark.parametrize("authorization", [None, "", "Bearer moira_wrong"])
def test_user_rejects_missing_and_invalid_token(container, authorization):
    container.request_service().set(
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
        container.security().get_user()
