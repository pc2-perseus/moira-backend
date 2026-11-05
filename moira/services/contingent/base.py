from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import datetime

from moira.models import Contingent, NBSContingent


class ContingentValueService(ABC):
    @abstractmethod
    def absolute_values(self, contingents: Sequence[Contingent]) -> dict[int, int]:
        """Absolute amount per Contingent id, derived from the relative shares."""


class ContingentPhaseService(ABC):
    @abstractmethod
    def assign(
        self,
        nbs_contingent: NBSContingent,
        org_unit_id: int | None,
        research_unit_id: int | None,
        relative_share: int,
        now: datetime,
    ) -> Contingent:
        """Assign a new share to a unit, ending the running phase if there is one."""

    @abstractmethod
    def remove(
        self,
        nbs_contingent: NBSContingent,
        org_unit_id: int | None,
        research_unit_id: int | None,
        now: datetime,
    ) -> None:
        """Remove future shares and end the running phase at tomorrow's boundary."""
