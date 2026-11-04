from abc import ABC, abstractmethod

from moira.schemas import UnitAccess, User


class UnitAccessService(ABC):
    @abstractmethod
    def get_access(self, user: User, nbs_id: int) -> UnitAccess:
        """
        The units of an NBS the user may access. Raises NotFoundError and ForbiddenError
        like NBSAccessService.
        """
