from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, create_engine

import moira.features.api_keys.datamodel
import moira.features.betreiberstandorte.datamodel
import moira.features.nbs.datamodel
import moira.features.org_units.datamodel
import moira.features.research_units.datamodel
import moira.internal.links  # noqa: F401 every model must be imported before it can be created
from moira.internal.settings import Settings

engine: Engine | None = None


def get_database_engine() -> Engine:
    global engine
    if not engine:
        engine = create_engine(
            Settings().database_url, connect_args={"check_same_thread": False}
        )

    return engine


def create_datamodel():
    SQLModel.metadata.create_all(get_database_engine())


def get_database_session():
    with Session(get_database_engine()) as session:
        yield session
