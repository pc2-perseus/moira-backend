from moira.core.exceptions import ForbiddenError
from moira.repositories.nbs import NBSRepository
from moira.schemas import User, UserScope
from moira.services import NBSService


class RepositoryNBSService(NBSService):
    def __init__(self, repository: NBSRepository):
        self.repository = repository

    def get_user_scope(self, user: User, nbs_id: int) -> UserScope:
        nbs = self.repository.find(id=nbs_id)
        if nbs is None or nbs.id_for_cid not in user.nbs_access:
            raise ForbiddenError("NBS not allowed")
        return UserScope(
            nbs_id=nbs.id,
            betreiberstandort_codes=user.nbs_access[nbs.id_for_cid],
        )
