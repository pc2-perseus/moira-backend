from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends

from moira.container import Container
from moira.repositories.nbs import NBSRepository
from moira.schemas import NBSListResponse
from moira.services import Security

router = APIRouter(prefix="/nbs", tags=["NBS"])


@router.get("")
@inject
def get(
    nbs_repository: Annotated[
        NBSRepository, Depends(Provide[Container.nbs_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
) -> NBSListResponse:
    user = security.get_user()

    # a Betreiberstandort sees all NBS assigned to it, an NBS only its own
    if user.betreiberstandort is not None:
        nbs = nbs_repository.find_by(betreiberstandort_code=user.betreiberstandort)
    else:
        nbs = nbs_repository.find_by(codes=user.nbs_access)

    return NBSListResponse.model_validate({"nbs": nbs})
