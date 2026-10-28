from dataclasses import dataclass

from moira.core.exceptions import ValidationError
from moira.repositories.betreiberstandort import BetreiberStandortRepository
from moira.repositories.resource import ResourceRepository

from .base import ValidationService


@dataclass(frozen=True)
class NBSContingentValidation:
    betreiberstandort_id: int
    nbs_id: int
    resource_id: int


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
