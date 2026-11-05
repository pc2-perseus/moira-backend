from moira.repositories.nbs import NBSRepository
from moira.repositories.org_unit import OrgUnitRepository
from moira.schemas import UnitAccess, User
from moira.services import NBSAccessService, UnitAccessService


class RepositoryUnitAccessService(UnitAccessService):
    def __init__(
        self,
        nbs_access_service: NBSAccessService,
        nbs_repository: NBSRepository,
        org_unit_repository: OrgUnitRepository,
    ):
        self.nbs_access_service = nbs_access_service
        self.nbs_repository = nbs_repository
        self.org_unit_repository = org_unit_repository

    def get_access(self, user: User, nbs_id: int) -> UnitAccess:
        nbs_access = self.nbs_access_service.get_access(user=user, nbs_id=nbs_id)
        project_ids = nbs_access.authorised_project_ids

        if project_ids is None:
            return UnitAccess(nbs_id=nbs_access.nbs_id)

        # a project ID on the NBS itself grants access to all of its units
        nbs = self.nbs_repository.find(id=nbs_access.nbs_id)
        if nbs is not None and nbs.authorised_project_id in project_ids:
            return UnitAccess(nbs_id=nbs_access.nbs_id)

        return UnitAccess(
            nbs_id=nbs_access.nbs_id,
            org_unit_ids=frozenset(
                self.org_unit_repository.find_subtree_ids(
                    nbs_id=nbs_access.nbs_id, authorised_project_ids=project_ids
                )
            ),
        )
