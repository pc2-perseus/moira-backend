from abc import ABC, abstractmethod
from collections.abc import Sequence


class AuditLog(ABC):
    @abstractmethod
    def write(self, lines: Sequence[str]) -> None:
        """Append finished audit lines to the audit log, in order."""
