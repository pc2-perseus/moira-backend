from dataclasses import dataclass

from moira.core.exceptions import ValidationError
from moira.repositories.org_unit import OrgUnitRepository
from moira.repositories.research_unit import ResearchUnitRepository

from .base import ValidationService


@dataclass(frozen=True)
class ContingentValidation:
    nbs_id: int
    org_unit_id: int | None
    research_unit_id: int | None


class ContingentUnitValidator(ValidationService[ContingentValidation]):
    def __init__(
        self,
        org_unit_repository: OrgUnitRepository,
        research_unit_repository: ResearchUnitRepository,
    ):
        self.org_unit_repository = org_unit_repository
        self.research_unit_repository = research_unit_repository

    def validate(self, value: ContingentValidation) -> None:
        # the unit must belong to the NBS of the NBSContingent
        if value.org_unit_id is not None:
            unit = self.org_unit_repository.find(id=value.org_unit_id)
        elif value.research_unit_id is not None:
            unit = self.research_unit_repository.find(id=value.research_unit_id)
        else:
            raise ValidationError("A unit is required")

        if unit is None or unit.nbs_id != value.nbs_id:
            raise ValidationError("Unit does not belong to this NBS")
