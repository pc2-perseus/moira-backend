from moira.core.exceptions import InvalidOperationError, NotFoundError
from moira.repositories.org_unit import OrgUnitRepository
from moira.services import ParentValidationService


class RepositoryParentValidationService(ParentValidationService):
    def __init__(self, repository: OrgUnitRepository):
        self.repository = repository

    def validate(
        self,
        parent_id: int | None,
        nbs_id: int,
        org_unit_id: int | None = None,
    ) -> None:
        if parent_id is None:
            return
        if org_unit_id is not None and parent_id == org_unit_id:
            raise InvalidOperationError("Org unit cannot be its own parent")
        parent = self.repository.find(id=parent_id)
        if parent is None or parent.nbs_id != nbs_id:
            raise NotFoundError("Parent org unit not found")
        if org_unit_id is not None and self._parent_creates_cycle(
            org_unit_id=org_unit_id, parent_id=parent_id, nbs_id=nbs_id
        ):
            raise InvalidOperationError("Org unit parent would create a cycle")

    def _parent_creates_cycle(
        self, org_unit_id: int, parent_id: int, nbs_id: int
    ) -> bool:
        parents = {
            org.id: org.parent_id for org in self.repository.find_by(nbs_id=nbs_id)
        }
        visited = {org_unit_id}
        ancestor = parent_id
        while ancestor is not None:
            if ancestor in visited:
                return True
            visited.add(ancestor)
            ancestor = parents.get(ancestor)
        return False
