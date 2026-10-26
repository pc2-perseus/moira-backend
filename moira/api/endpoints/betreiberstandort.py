from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, HTTPException, Query

from moira.container import Container
from moira.core.exceptions import ForbiddenError, UnauthorizedError
from moira.repositories.betreiberstandort import BetreiberStandortRepository
from moira.schemas import BetreiberStandorteResponse
from moira.services import NBSService, Security

router = APIRouter(
    prefix="/betreiberstandorte",
    tags=["Betreiberstandort"],
)


@router.get("")
@inject
def get(
    betreiberstandort_repository: Annotated[
        BetreiberStandortRepository,
        Depends(Provide[Container.betreiberstandort_repository]),
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    nbs_service: Annotated[NBSService, Depends(Provide[Container.nbs_service])],
    nbs_id: Annotated[int, Query(gt=0)],
) -> BetreiberStandorteResponse:
    try:
        user_scope = nbs_service.get_user_scope(user=security.get_user(), nbs_id=nbs_id)

        return BetreiberStandorteResponse.model_validate(
            {
                "betreiberstandorte": betreiberstandort_repository.find_by(
                    nbs_id=user_scope.nbs_id, codes=user_scope.betreiberstandort_codes
                )
            }
        )
    except ForbiddenError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except UnauthorizedError as error:
        raise HTTPException(
            status_code=401, detail=str(error), headers={"WWW-Authenticate": "Bearer"}
        ) from error
