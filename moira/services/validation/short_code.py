from dataclasses import dataclass

from moira.core.exceptions import ValidationError
from moira.repositories.org_unit import OrgUnitRepository
from moira.repositories.research_unit import ResearchUnitRepository

from .base import ValidationService


@dataclass(frozen=True)
class UnitShortCodeValidation:
    nbs_id: int
    short_code: str


class UnitShortCodeValidator(ValidationService[UnitShortCodeValidation]):
    """A short code is unique within an NBS across OrgUnits and ResearchUnits."""

    def __init__(
        self,
        org_unit_repository: OrgUnitRepository,
        research_unit_repository: ResearchUnitRepository,
    ):
        self.org_unit_repository = org_unit_repository
        self.research_unit_repository = research_unit_repository

    def validate(self, value: UnitShortCodeValidation) -> None:
        if self.org_unit_repository.find_by(
            nbs_id=value.nbs_id, short_code=value.short_code
        ) or self.research_unit_repository.find_by(
            nbs_id=value.nbs_id, short_code=value.short_code
        ):
            raise ValidationError("Short code already exists in this NBS")
