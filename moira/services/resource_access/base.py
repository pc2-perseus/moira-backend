from abc import ABC, abstractmethod

from moira.schemas import User


class ResourceAccessService(ABC):
    @abstractmethod
    def get_readable_betreiberstandort_ids(
        self, user: User, nbs_id: int | None
    ) -> list[int]:
        """IDs of the Betreiberstandorte whose resources the user may read."""

    @abstractmethod
    def get_writable_betreiberstandort_id(self, user: User) -> int:
        """ID of the Betreiberstandort whose resources the user may change."""
