import json
from collections.abc import Callable
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import event, inspect
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapper, Session
from sqlalchemy.orm.attributes import NO_VALUE

from moira.core.exceptions import UnauthorizedError
from moira.models import Contingent, NBSContingent, OrgUnit, ResearchUnit

from .base import AuditLog

AUDITED_MODELS = (OrgUnit, ResearchUnit, NBSContingent, Contingent)
_SESSION_KEY = "audit"


def _format(value: Any) -> str:
    return json.dumps(value, default=str, ensure_ascii=False)


class AuditTrail:
    """
    The audit entries of one request. They are collected while the session flushes and
    only written after a successful commit, so rejected requests leave no trace.
    """

    def __init__(
        self,
        log: AuditLog,
        actor: Callable[[], str],
        clock: Callable[[], datetime],
    ):
        self.request_id = uuid4().hex[:12]
        self._log = log
        self._actor = actor
        self._clock = clock
        self._entries: list[str] = []

    def add(self, entry: str) -> None:
        self._entries.append(entry)

    def discard(self) -> None:
        self._entries.clear()

    def flush(self) -> None:
        if not self._entries:
            return
        entries, self._entries = self._entries, []
        prefix = (
            f"{self._clock().isoformat()} request={self.request_id} "
            f"actor={_format(self._actor())}"
        )
        self._log.write([f"{prefix} {entry}" for entry in entries])


def actor_name(get_user: Callable[[], Any]) -> Callable[[], str]:
    def actor() -> str:
        try:
            user = get_user()
        except UnauthorizedError:
            return "anonymous"
        return f"{user.name} <{user.email}>"

    return actor


def attach(session: Session, trail: AuditTrail) -> None:
    session.info[_SESSION_KEY] = trail


def record_assignment(
    session: Session,
    action: str,
    *,
    nbs_contingent_id: int,
    org_unit_id: int | None,
    research_unit_id: int | None,
    old_share: int | None,
    new_share: int | None,
    effective_from: datetime,
) -> None:
    """The business view of a contingent change, next to the row changes it causes."""
    trail: AuditTrail | None = session.info.get(_SESSION_KEY)
    if trail is None:
        return
    unit = (
        f"org_unit#{org_unit_id}"
        if org_unit_id is not None
        else f"research_unit#{research_unit_id}"
    )
    trail.add(
        f"{action} nbs_contingent#{nbs_contingent_id} {unit} "
        f"relative_share: {_format(old_share)} -> {_format(new_share)} "
        f"effective_from: {_format(effective_from)}"
    )


def _row_entry(action: str, target: Any, changes: list[tuple[str, Any, Any]]) -> str:
    table = target.__tablename__
    fields = "; ".join(
        f"{name}: {_format(old)} -> {_format(new)}" for name, old, new in changes
    )
    return f"{action} {table}#{target.id} {fields}"


def _loaded_columns(target: Any) -> list[tuple[str, Any]]:
    state = inspect(target)
    columns = []
    for column in state.mapper.column_attrs:
        value = state.attrs[column.key].loaded_value
        if value is not NO_VALUE:
            columns.append((column.key, value))
    return columns


def _trail(target: Any) -> AuditTrail | None:
    session = inspect(target).session
    return session.info.get(_SESSION_KEY) if session is not None else None


def _after_insert(mapper: Mapper, connection: Connection, target: Any) -> None:
    if (trail := _trail(target)) is not None:
        changes = [(name, None, value) for name, value in _loaded_columns(target)]
        trail.add(_row_entry("INSERT", target, changes))


def _after_update(mapper: Mapper, connection: Connection, target: Any) -> None:
    if (trail := _trail(target)) is None:
        return
    state = inspect(target)
    changes = []
    for column in state.mapper.column_attrs:
        history = state.attrs[column.key].history
        if not history.has_changes():
            continue
        old = history.deleted[0] if history.deleted else None
        new = history.added[0] if history.added else None
        if old != new:
            changes.append((column.key, old, new))
    if changes:
        trail.add(_row_entry("UPDATE", target, changes))


def _after_delete(mapper: Mapper, connection: Connection, target: Any) -> None:
    if (trail := _trail(target)) is not None:
        changes = [(name, value, None) for name, value in _loaded_columns(target)]
        trail.add(_row_entry("DELETE", target, changes))


def _after_commit(session: Session) -> None:
    if (trail := session.info.get(_SESSION_KEY)) is not None:
        trail.flush()


def _after_rollback(session: Session) -> None:
    if (trail := session.info.get(_SESSION_KEY)) is not None:
        trail.discard()


_installed = False


def install() -> None:
    """
    Register the audit events once. Only sessions with an attached AuditTrail are
    audited. The mapper events do not see bulk statements (session.exec(update(...))),
    so changes to the audited models must go through the ORM.
    """
    global _installed
    if _installed:
        return
    _installed = True
    for model in AUDITED_MODELS:
        event.listen(model, "after_insert", _after_insert)
        event.listen(model, "after_update", _after_update)
        event.listen(model, "after_delete", _after_delete)
    event.listen(Session, "after_commit", _after_commit)
    event.listen(Session, "after_rollback", _after_rollback)
