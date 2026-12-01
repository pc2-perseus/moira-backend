from dependency_injector.containers import DeclarativeContainer
from dependency_injector.providers import (
    ContextLocalResource,
    Dependency,
    Factory,
    Provider,
    Resource,
)
from sqlmodel import Session

from moira.db.database import Database
from moira.db.session import request_session
from moira.services.audit.recorder import AuditTrail


class Container(DeclarativeContainer):
    url: Dependency[str] = Dependency(instance_of=str)
    audit_trail: Dependency[AuditTrail] = Dependency(instance_of=AuditTrail)

    database: Provider[Database] = Resource(Database, url=url)
    session_factory: Provider[Session] = Factory(Session, bind=database.provided.engine)
    session = ContextLocalResource(
        request_session,
        session_factory=session_factory.provider,
        audit_trail=audit_trail.provider,
    )
