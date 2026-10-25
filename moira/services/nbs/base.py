from abc import ABC, abstractmethod

from moira.schemas import User, UserScope


class NBSService(ABC):
    @abstractmethod
    def get_user_scope(self, user: User, nbs_id: int) -> UserScope:
        pass
