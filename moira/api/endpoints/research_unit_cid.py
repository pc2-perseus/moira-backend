from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Path, Query
from pydantic import PositiveInt

from moira.container import Container
from moira.core.exceptions import ForbiddenError, NotFoundError
from moira.repositories.betreiberstandort import BetreiberStandortRepository
from moira.repositories.research_unit import ResearchUnitRepository
from moira.repositories.research_unit_to_betreiberstandort import (
    ResearchUnitToBetreiberStandortRepository,
)
from moira.schemas import User
from moira.schemas.research_unit import (
    ResearchUnitCIDRequestModel,
    ResearchUnitCIDResponse,
)
from moira.services import NBSAccessService, UnitAccessService

router = APIRouter(prefix="/research-unit", tags=["Research Unit"])


@inject
def _check_access(
    id: PositiveInt,
    betreiberstandort_id: PositiveInt,
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.repositories.research_unit])
    ],
    betreiberstandort_repository: Annotated[
        BetreiberStandortRepository,
        Depends(Provide[Container.repositories.betreiberstandort]),
    ],
    unit_access_service: Annotated[
        UnitAccessService, Depends(Provide[Container.unit_access_service])
    ],
    nbs_access_service: Annotated[
        NBSAccessService, Depends(Provide[Container.nbs_access_service])
    ],
    user: Annotated[User, Depends(Provide[Container.services.current_user])],
) -> None:
    unit = research_unit_repository.find(id=id)
    if unit is None:
        raise NotFoundError("Research unit not found")
    access = unit_access_service.get_access(user=user, nbs_id=unit.nbs_id)
    if not access.allows_research_unit(unit.parent_id):
        raise NotFoundError("Research unit not found")
    nbs_access = nbs_access_service.get_access(user=user, nbs_id=unit.nbs_id)
    providers = betreiberstandort_repository.find_by(
        nbs_id=unit.nbs_id, codes=nbs_access.betreiberstandort_codes
    )
    for provider in providers:
        if provider.id == betreiberstandort_id:
            return

    raise ForbiddenError("Provider not allowed")


@router.get("/{id}/cid", dependencies=[Depends(_check_access)])
@inject
def get_research_unit_cid(
    id: Annotated[int, Path(gt=0)],
    betreiberstandort_id: Annotated[int, Query(gt=0)],
    repository: Annotated[
        ResearchUnitToBetreiberStandortRepository,
        Depends(Provide[Container.repositories.research_unit_to_betreiberstandort]),
    ],
) -> ResearchUnitCIDResponse:
    link = repository.find(
        research_unit_id=id, betreiberstandort_id=betreiberstandort_id
    )

    return ResearchUnitCIDResponse(cid=link.cid if link is not None else None)


@router.put("/{id}/cid", dependencies=[Depends(_check_access)])
@inject
def set_research_unit_cid(
    body: ResearchUnitCIDRequestModel,
    id: Annotated[int, Path(gt=0)],
    betreiberstandort_id: Annotated[int, Query(gt=0)],
    repository: Annotated[
        ResearchUnitToBetreiberStandortRepository,
        Depends(Provide[Container.repositories.research_unit_to_betreiberstandort]),
    ],
) -> ResearchUnitCIDResponse:
    repository.set_cid(
        research_unit_id=id, betreiberstandort_id=betreiberstandort_id, cid=body.cid
    )

    return ResearchUnitCIDResponse(cid=body.cid)
