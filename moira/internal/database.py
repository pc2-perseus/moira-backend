# every model must be imported before it can be created
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, create_engine

import moira.features.org_units.datamodel  # noqa: F401
from moira.internal.settings import Settings


def get_database_engine() -> Engine:
    return create_engine(
        Settings().database_url, connect_args={"check_same_thread": False}
    )


def create_datamodel():
    engine = get_database_engine()
    SQLModel.metadata.create_all(engine)


def get_database_session():
    engine = get_database_engine()
    with Session(engine) as session:
        yield session
