from dataclasses import dataclass

from moira.core.exceptions import ValidationError
from moira.repositories.org_unit import OrgUnitRepository

from .base import ValidationService


@dataclass(frozen=True)
class ParentValidation:
    parent_id: int | None
    nbs_id: int
    org_unit_id: int | None = None


class ParentSelfReferenceValidator(ValidationService[ParentValidation]):
    def validate(self, value: ParentValidation) -> None:
        if value.org_unit_id is not None and value.parent_id == value.org_unit_id:
            raise ValidationError("Org unit cannot be its own parent")


class ParentScopeValidator(ValidationService[ParentValidation]):
    def __init__(self, repository: OrgUnitRepository):
        self.repository = repository

    def validate(self, value: ParentValidation) -> None:
        if value.parent_id is None:
            return
        parent = self.repository.find(id=value.parent_id)
        if parent is None or parent.nbs_id != value.nbs_id:
            raise ValidationError("Parent org unit not found")


class ParentCycleValidator(ValidationService[ParentValidation]):
    def __init__(self, repository: OrgUnitRepository):
        self.repository = repository

    def validate(self, value: ParentValidation) -> None:
        if value.parent_id is None or value.org_unit_id is None:
            return
        parents = {
            org.id: org.parent_id
            for org in self.repository.find_by(nbs_id=value.nbs_id)
        }
        visited = {value.org_unit_id}
        ancestor = value.parent_id
        while ancestor is not None:
            if ancestor in visited:
                raise ValidationError("Org unit parent would create a cycle")
            visited.add(ancestor)
            ancestor = parents.get(ancestor)
