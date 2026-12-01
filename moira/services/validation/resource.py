from dataclasses import dataclass

from moira.core.exceptions import ValidationError
from moira.repositories.resource import ResourceRepository

from .base import ValidationService


@dataclass(frozen=True)
class ResourceValidation:
    betreiberstandort_id: int
    short_code: str
    resource_id: int | None = None


class ResourceShortCodeValidator(ValidationService[ResourceValidation]):
    def __init__(self, repository: ResourceRepository):
        self.repository = repository

    def validate(self, value: ResourceValidation) -> None:
        duplicates = self.repository.find_by(
            betreiberstandort_ids=[value.betreiberstandort_id],
            short_code=value.short_code,
        )
        if any(resource.id != value.resource_id for resource in duplicates):
            raise ValidationError("Resource short code already exists")
