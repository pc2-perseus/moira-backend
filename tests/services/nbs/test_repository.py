import pytest

from moira.core.exceptions import ForbiddenError
from moira.schemas import User


def _user(nbs: str, betreiberstandorte: list[str] | None) -> User:
    return User(
        name="Stella Siegen",
        email="staff-siegen@example.com",
        nbs_access={nbs: betreiberstandorte or []},
    )


@pytest.mark.parametrize("betreiberstandorte", [None, []])
def test_scope_without_betreiberstandorte(nbs_service, data, betreiberstandorte):
    scope = nbs_service.get_user_scope(_user("01", betreiberstandorte), data["nbs_01"])

    assert scope.nbs_id == data["nbs_01"]


def test_scope_unknown_nbs_is_forbidden(nbs_service, data):
    with pytest.raises(ForbiddenError, match="NBS not allowed"):
        nbs_service.get_user_scope(_user("99", ["01"]), data["nbs_01"])
