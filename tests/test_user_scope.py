import pytest
from fastapi import HTTPException

from moira.features.security.user import User, get_user_scope


def _user(nbs: str, betreiberstandorte: list[str] | None) -> User:
    return User(
        name="Stella Siegen",
        email="staff-siegen@example.com",
        nbs_access={nbs: betreiberstandorte or []},
    )


@pytest.mark.parametrize("betreiberstandorte", [None, [], ["01", "02"], ["99"]])
def test_scope_authorizes_nbs_independently_of_provider_grants(
    database_session, data, betreiberstandorte
):
    scope = get_user_scope(
        _user("01", betreiberstandorte), database_session, data["nbs_01"]
    )

    assert scope.nbs_id == data["nbs_01"]


def test_scope_unknown_nbs_is_forbidden(database_session, data):
    with pytest.raises(HTTPException) as exc_info:
        get_user_scope(_user("99", ["01"]), database_session, data["nbs_01"])

    assert exc_info.value.status_code == 403
