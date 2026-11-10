from typing import Annotated

from dependency_injector.wiring import inject
from fastapi import APIRouter, Query

from moira.api import Depends
from moira.container import Container
from moira.repositories.betreiberstandort import BetreiberStandortRepository
from moira.schemas import BetreiberStandorteResponse, User
from moira.services import NBSAccessService

router = APIRouter(
    prefix="/betreiberstandorte",
    tags=["Betreiberstandort"],
)


@router.get("")
@inject
def get(
    nbs_id: Annotated[int, Query(gt=0)],
    betreiberstandort_repository: BetreiberStandortRepository = Depends(
        Container.repositories.betreiberstandort
    ),
    user: User = Depends(Container.services.current_user),
    nbs_access_service: NBSAccessService = Depends(Container.nbs_access_service),
) -> BetreiberStandorteResponse:
    nbs_access = nbs_access_service.get_access(user=user, nbs_id=nbs_id)

    return BetreiberStandorteResponse.model_validate(
        {
            "betreiberstandorte": betreiberstandort_repository.find_by(
                nbs_id=nbs_access.nbs_id, codes=nbs_access.betreiberstandort_codes
            )
        }
    )
