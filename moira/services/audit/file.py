import logging
from collections.abc import Iterator, Sequence
from logging.handlers import WatchedFileHandler
from pathlib import Path
from uuid import uuid4

from .base import AuditLog


class FileAuditLog(AuditLog):
    """
    Writes the audit log to a file that contains nothing else. A logger of its own
    without propagation keeps other logging out of the file and the audit lines out of
    other logs. The WatchedFileHandler reopens the file after a log rotation.
    """

    def __init__(self, path: str | Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._logger = logging.getLogger(f"moira.audit.{uuid4().hex}")
        self._logger.setLevel(logging.INFO)
        self._logger.propagate = False
        self._handler = WatchedFileHandler(path, encoding="utf-8")
        self._handler.setFormatter(logging.Formatter("%(message)s"))
        self._logger.addHandler(self._handler)

    def write(self, lines: Sequence[str]) -> None:
        for line in lines:
            self._logger.info(line)

    def close(self) -> None:
        self._logger.removeHandler(self._handler)
        self._handler.close()


def file_audit_log_lifecycle(path: str) -> Iterator[FileAuditLog]:
    audit_log = FileAuditLog(path=path)
    try:
        yield audit_log
    finally:
        audit_log.close()
