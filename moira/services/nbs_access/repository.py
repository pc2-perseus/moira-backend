from moira.core.exceptions import ForbiddenError, NotFoundError
from moira.repositories.nbs import NBSRepository
from moira.schemas import NBSAccess, User
from moira.services import NBSAccessService


class RepositoryNBSAccessService(NBSAccessService):
    def __init__(self, repository: NBSRepository):
        self.repository = repository

    def get_access(self, user: User, nbs_id: int) -> NBSAccess:
        nbs = self.repository.find(id=nbs_id)

        if nbs is None:
            raise NotFoundError("NBS not found")

        if nbs.id_for_cid not in user.nbs_access:
            raise ForbiddenError("NBS not allowed")

        assert nbs.id is not None

        return NBSAccess(
            nbs_id=nbs.id,
            betreiberstandort_codes=user.nbs_access[nbs.id_for_cid],
            authorised_project_ids=user.authorised_project_ids.get(nbs.id_for_cid),
        )
