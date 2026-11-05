from collections.abc import Callable, Iterator
from contextlib import contextmanager

from sqlmodel import Session

from moira.services.audit.recorder import AuditTrail, attach, install

install()


@contextmanager
def request_session(
    session_factory: Callable[[], Session], audit_trail: Callable[[], AuditTrail]
) -> Iterator[Session]:
    with session_factory() as session:
        # every change made through a request session is audited
        attach(session, audit_trail())
        try:
            yield session
        finally:
            # HTTP errors can be handled before control returns to this resource.
            # Always discard pending work; repository commits remain explicit.
            session.rollback()
