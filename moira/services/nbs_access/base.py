from abc import ABC, abstractmethod

from moira.schemas import NBSAccess, User


class NBSAccessService(ABC):
    @abstractmethod
    def get_access(self, user: User, nbs_id: int) -> NBSAccess:
        pass
