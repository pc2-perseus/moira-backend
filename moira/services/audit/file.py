import logging
from collections.abc import Sequence
from contextlib import AbstractContextManager
from logging.handlers import WatchedFileHandler
from pathlib import Path
from types import TracebackType
from typing import Self
from uuid import uuid4

from .base import AuditLog


class FileAuditLog(AuditLog, AbstractContextManager["FileAuditLog"]):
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

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def write(self, lines: Sequence[str]) -> None:
        for line in lines:
            self._logger.info(line)

    def close(self) -> None:
        self._logger.removeHandler(self._handler)
        self._handler.close()
