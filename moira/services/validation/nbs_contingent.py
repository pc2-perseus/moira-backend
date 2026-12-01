from dataclasses import dataclass
from datetime import datetime

from moira.core.exceptions import ValidationError
from moira.models import NBSContingent
from moira.repositories.betreiberstandort import BetreiberStandortRepository
from moira.repositories.contingent import ContingentRepository
from moira.repositories.resource import ResourceRepository
from moira.services.contingent.time import as_utc

from .base import ValidationService


@dataclass(frozen=True)
class NBSContingentValidation:
    betreiberstandort_id: int
    nbs_id: int
    resource_id: int
    # only set when an existing NBSContingent is updated
    stored: NBSContingent | None = None
    value: int | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None


class NBSContingentNBSValidator(ValidationService[NBSContingentValidation]):
    def __init__(self, repository: BetreiberStandortRepository):
        self.repository = repository

    def validate(self, value: NBSContingentValidation) -> None:
        # the NBS must be allowed to use the Betreiberstandort
        standorte = self.repository.find_by(nbs_id=value.nbs_id)
        if all(standort.id != value.betreiberstandort_id for standort in standorte):
            raise ValidationError("NBS is not assigned to this Betreiberstandort")


class NBSContingentResourceValidator(ValidationService[NBSContingentValidation]):
    def __init__(self, repository: ResourceRepository):
        self.repository = repository

    def validate(self, value: NBSContingentValidation) -> None:
        # the resource must be offered by the Betreiberstandort
        resource = self.repository.find(id=value.resource_id)
        if (
            resource is None
            or resource.betreiberstandort_id != value.betreiberstandort_id
        ):
            raise ValidationError("Resource does not belong to this Betreiberstandort")


class NBSContingentDistributionValidator(ValidationService[NBSContingentValidation]):
    """
    As soon as a NBSContingent is distributed (it has Contingent phases) it may only be
    extended: the timeframe has to include all phases, NBS, resource and value stay.
    """

    def __init__(self, repository: ContingentRepository):
        self.repository = repository

    def validate(self, value: NBSContingentValidation) -> None:
        stored = value.stored
        if stored is None or stored.id is None:
            return
        phases = self.repository.find_by(nbs_contingent_id=stored.id)
        if not phases:
            return

        if value.nbs_id != stored.nbs_id:
            raise ValidationError(
                "NBS cannot be changed because the contingent is already distributed"
            )
        if value.resource_id != stored.resource_id:
            raise ValidationError(
                "Resource cannot be changed because the contingent is already distributed"
            )
        if value.value is not None and value.value != stored.value:
            raise ValidationError(
                "Value cannot be changed because the contingent is already distributed"
            )

        first = min(as_utc(phase.start_date) for phase in phases)
        last = max(as_utc(phase.end_date) for phase in phases)
        if value.start_date is not None and as_utc(value.start_date) > first:
            raise ValidationError(
                f"Start date must not be after {first.isoformat()}, "
                "the start of the first distribution"
            )
        if value.end_date is not None and as_utc(value.end_date) < last:
            raise ValidationError(
                f"End date must not be before {last.isoformat()}, "
                "the end of the last distribution"
            )
