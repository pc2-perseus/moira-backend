from collections.abc import Callable, Iterator
from contextlib import contextmanager

from sqlmodel import Session


@contextmanager
def request_session(session_factory: Callable[[], Session]) -> Iterator[Session]:
    with session_factory() as session:
        try:
            yield session
        finally:
            # HTTP errors can be handled before control returns to this resource.
            # Always discard pending work; repository commits remain explicit.
            session.rollback()
