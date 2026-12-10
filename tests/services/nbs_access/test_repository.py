import pytest

from moira.core.exceptions import ForbiddenError
from moira.schemas import User


def _user(nbs: str, betreiberstandorte: list[str] | None) -> User:
    return User(
        name="Stella Selfkant",
        email="staff-selfkant@example.com",
        nbs_access={nbs: betreiberstandorte or []},
    )


@pytest.mark.parametrize("betreiberstandorte", [None, []])
def test_access_without_betreiberstandorte(
    nbs_access_service, data, betreiberstandorte
):
    access = nbs_access_service.get_access(
        _user("01", betreiberstandorte), data["nbs_01"]
    )

    assert access.nbs_id == data["nbs_01"]


def test_access_unknown_nbs_is_forbidden(nbs_access_service, data):
    with pytest.raises(ForbiddenError, match="NBS not allowed"):
        nbs_access_service.get_access(_user("99", ["01"]), data["nbs_01"])
