from abc import ABC, abstractmethod


class ParentValidationService(ABC):
    @abstractmethod
    def validate(
        self,
        parent_id: int | None,
        nbs_id: int,
        org_unit_id: int | None = None,
    ) -> None:
        """Validate parent scope and, for organization updates, reject cycles."""
