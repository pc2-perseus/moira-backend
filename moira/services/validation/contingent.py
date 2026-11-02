from dataclasses import dataclass
from datetime import datetime

from moira.core.exceptions import ValidationError
from moira.models import OrgUnit, ResearchUnit
from moira.repositories.contingent import ContingentRepository
from moira.repositories.org_unit import OrgUnitRepository
from moira.repositories.research_unit import ResearchUnitRepository
from moira.services.contingent.time import as_utc

from .base import ValidationService


@dataclass(frozen=True)
class ContingentValidation:
    nbs_id: int
    nbs_contingent_id: int
    now: datetime
    org_unit_id: int | None
    research_unit_id: int | None


def _find_unit(
    value: ContingentValidation,
    org_unit_repository: OrgUnitRepository,
    research_unit_repository: ResearchUnitRepository,
) -> OrgUnit | ResearchUnit:
    # the request schema guarantees that exactly one of the ids is set
    if value.org_unit_id is not None:
        unit = org_unit_repository.find(id=value.org_unit_id)
        if unit is None:
            raise ValidationError(f"Org unit {value.org_unit_id} not found")
    elif value.research_unit_id is not None:
        unit = research_unit_repository.find(id=value.research_unit_id)
        if unit is None:
            raise ValidationError(f"Research unit {value.research_unit_id} not found")
    else:
        raise ValidationError(
            "Exactly one of org_unit_id and research_unit_id is needed"
        )
    return unit


class ContingentUnitValidator(ValidationService[ContingentValidation]):
    def __init__(
        self,
        org_unit_repository: OrgUnitRepository,
        research_unit_repository: ResearchUnitRepository,
    ):
        self.org_unit_repository = org_unit_repository
        self.research_unit_repository = research_unit_repository

    def validate(self, value: ContingentValidation) -> None:
        if (value.org_unit_id is None) == (value.research_unit_id is None):
            raise ValidationError(
                "exactly one of org_unit_id and research_unit_id is needed"
            )
        # the unit must belong to the NBS of the NBSContingent
        unit = _find_unit(
            value, self.org_unit_repository, self.research_unit_repository
        )
        if unit.nbs_id != value.nbs_id:
            raise ValidationError("Unit does not belong to this NBS")


class ContingentParentValidator(ValidationService[ContingentValidation]):
    def __init__(
        self,
        org_unit_repository: OrgUnitRepository,
        research_unit_repository: ResearchUnitRepository,
        contingent_repository: ContingentRepository,
    ):
        self.org_unit_repository = org_unit_repository
        self.research_unit_repository = research_unit_repository
        self.contingent_repository = contingent_repository

    def validate(self, value: ContingentValidation) -> None:
        # a share only makes sense if the parent OrgUnit has a share itself
        unit = _find_unit(
            value, self.org_unit_repository, self.research_unit_repository
        )
        if unit.parent_id is None:
            return
        now = as_utc(value.now)
        parent_shares = self.contingent_repository.find_by(
            nbs_contingent_id=value.nbs_contingent_id, org_unit_id=unit.parent_id
        )
        if not any(as_utc(share.end_date) > now for share in parent_shares):
            parent = self.org_unit_repository.find(id=unit.parent_id)
            name = parent.name if parent is not None else str(unit.parent_id)
            raise ValidationError(
                f"The parent org unit '{name}' has no contingent in this NBSContingent; "
                "assign a share to it first"
            )
