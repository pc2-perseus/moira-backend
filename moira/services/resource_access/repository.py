from moira.core.exceptions import ForbiddenError, ValidationError
from moira.repositories.betreiberstandort import BetreiberStandortRepository
from moira.schemas import User
from moira.services import NBSAccessService, ResourceAccessService


class RepositoryResourceAccessService(ResourceAccessService):
    def __init__(
        self,
        repository: BetreiberStandortRepository,
        nbs_access_service: NBSAccessService,
    ):
        self.repository = repository
        self.nbs_access_service = nbs_access_service

    def get_readable_betreiberstandort_ids(
        self, user: User, nbs_id: int | None
    ) -> list[int]:
        # a Betreiberstandort only sees its own resources
        if user.betreiberstandort is not None:
            return [self.get_writable_betreiberstandort_id(user=user)]

        if nbs_id is None:
            raise ValidationError("nbs_id is required")

        nbs_access = self.nbs_access_service.get_access(user=user, nbs_id=nbs_id)
        return self._ids(
            self.repository.find_by(
                nbs_id=nbs_access.nbs_id, codes=nbs_access.betreiberstandort_codes
            )
        )

    def get_writable_betreiberstandort_id(self, user: User) -> int:
        if user.betreiberstandort is None:
            raise ForbiddenError("Only a Betreiberstandort may change resources")

        ids = self._ids(self.repository.find_by(codes=[user.betreiberstandort]))
        if not ids:
            raise ForbiddenError("Betreiberstandort not allowed")
        return ids[0]

    @staticmethod
    def _ids(standorte) -> list[int]:
        return [standort.id for standort in standorte if standort.id is not None]
