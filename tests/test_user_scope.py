import pytest
from fastapi import HTTPException
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from moira.features.org_units.datamodel import (
    NBS,
    BetreiberStandort,
    NBSToBetreiberStandort,
)
from moira.features.security.user import User, get_user_scope


@pytest.fixture
def database_session():
    # StaticPool: all sessions share the same in-memory database
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    with Session(engine) as session:
        yield session


@pytest.fixture
def data(database_session: Session) -> dict[str, int]:
    """
    NBS 01 may use the Betreiberstandorte 01 and 02, NBS 02 only 03.
    Returns the database IDs, keyed by the id_for_cid code with a prefix.
    """
    nbs = {
        code: NBS(name=code, short_code=code, id_for_cid=code) for code in ("01", "02")
    }
    standorte = {
        code: BetreiberStandort(name=code, short_code=code, id_for_cid=code)
        for code in ("01", "02", "03")
    }
    database_session.add_all([*nbs.values(), *standorte.values()])
    database_session.commit()

    # the IDs are set by the database on commit
    ids: dict[str, int] = {}
    for code, entry in nbs.items():
        assert entry.id is not None
        ids[f"nbs_{code}"] = entry.id
    for code, standort in standorte.items():
        assert standort.id is not None
        ids[f"bs_{code}"] = standort.id

    for nbs_code, standort_code in [("01", "01"), ("01", "02"), ("02", "03")]:
        database_session.add(
            NBSToBetreiberStandort(
                nbs_id=ids[f"nbs_{nbs_code}"],
                betreiberstandort_id=ids[f"bs_{standort_code}"],
            )
        )
    database_session.commit()

    return ids


def _user(nbs: str, betreiberstandorte: list[str] | None) -> User:
    return User(
        name="Stella Siegen",
        email="staff-siegen@example.com",
        nbs=nbs,
        betreiberstandorte=betreiberstandorte,
    )


def test_scope_contains_nbs_and_betreiberstandorte(database_session, data):
    scope = get_user_scope(_user("01", ["01", "02"]), database_session)

    assert scope.nbs_id == data["nbs_01"]
    assert sorted(scope.betreiberstandort_ids) == sorted([data["bs_01"], data["bs_02"]])


def test_scope_drops_betreiberstandort_not_allowed_for_nbs(database_session, data):
    # the token claims Betreiberstandort 03, but only NBS 02 may use it
    scope = get_user_scope(_user("01", ["01", "03"]), database_session)

    assert scope.betreiberstandort_ids == [data["bs_01"]]


def test_scope_does_not_leak_links_of_other_nbs(database_session, data):
    scope = get_user_scope(_user("02", ["01", "02", "03"]), database_session)

    assert scope.nbs_id == data["nbs_02"]
    assert scope.betreiberstandort_ids == [data["bs_03"]]


def test_scope_ignores_unknown_betreiberstandort_code(database_session, data):
    scope = get_user_scope(_user("01", ["01", "99"]), database_session)

    assert scope.betreiberstandort_ids == [data["bs_01"]]


@pytest.mark.parametrize("betreiberstandorte", [None, []])
def test_scope_without_betreiberstandorte(database_session, data, betreiberstandorte):
    scope = get_user_scope(_user("01", betreiberstandorte), database_session)

    assert scope.nbs_id == data["nbs_01"]
    assert scope.betreiberstandort_ids == []


def test_scope_unknown_nbs_is_forbidden(database_session, data):
    with pytest.raises(HTTPException) as exc_info:
        get_user_scope(_user("99", ["01"]), database_session)

    assert exc_info.value.status_code == 403
