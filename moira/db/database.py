from collections.abc import AsyncIterator
from contextlib import AbstractContextManager
from types import TracebackType
from typing import Self
from urllib.parse import unquote, urlsplit

from sqlalchemy import Engine
from sqlalchemy.engine import URL
from sqlmodel import Session, create_engine

import moira.models  # noqa: F401 register all ORM models


def sqlalchemy_url(database_url: str) -> URL:
    url = urlsplit(database_url)
    if url.scheme != "sqlite" or url.netloc:
        raise ValueError(
            "DATABASE_URL must use dbmate's SQLite format: sqlite:path/to/database.db"
        )
    if url.query or url.fragment:
        raise ValueError(
            "SQLite database URLs must escape paths and contain no query or fragment"
        )
    path = unquote(url.path)
    if not path or path == ":memory:" or path.startswith("file:"):
        raise ValueError("DATABASE_URL must point to a file-backed SQLite database")
    return URL.create("sqlite", database=path)


class Database(AbstractContextManager["Database"]):
    def __init__(self, url: str):
        self.url = url

    def __enter__(self) -> Self:
        self.engine: Engine = create_engine(
            sqlalchemy_url(database_url=self.url),
            connect_args={"check_same_thread": False},
        )
        try:
            # Verify connectivity now instead of failure on a request
            with self.engine.connect():
                pass
        except BaseException:
            self.engine.dispose()
            raise
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.engine.dispose()

    def session(self) -> Session:
        return Session(bind=self.engine)


async def database_lifecycle(database: Database) -> AsyncIterator[Database]:
    """Own the connection lifetime without making database consumers asynchronous."""
    with database:
        yield database
