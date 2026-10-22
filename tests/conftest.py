import os

# do not depend on the environment of the machine running the tests;
# set at import time because moira reads the settings when it is imported
os.environ["JWT_SECRET_KEY"] = "test-secret-key-with-at-least-32-bytes"

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from moira.features.betreiberstandorte.datamodel import BetreiberStandort
from moira.features.nbs.datamodel import NBS
from moira.internal.links import NBSToBetreiberStandort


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
