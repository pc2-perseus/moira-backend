from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Path

from moira.container import Container
from moira.core.exceptions import ForbiddenError, NotFoundError
from moira.repositories.nbs import NBSRepository
from moira.schemas import (
    NBSAuthorizedGroupIdRequestModel,
    NBSListResponse,
    NBSResponse,
)
from moira.services import NBSAccessService, Security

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


@router.get("/{id}")
@inject
def get_nbs(
    id: Annotated[int, Path(gt=0)],
    nbs_repository: Annotated[
        NBSRepository, Depends(Provide[Container.nbs_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
) -> NBSResponse:
    user = security.get_user()
    nbs = nbs_repository.find(id=id)
    if nbs is None:
        raise NotFoundError("NBS not found")

    if user.betreiberstandort is not None:
        assigned = nbs_repository.find_by(betreiberstandort_code=user.betreiberstandort)
        allowed = any(site.id == id for site in assigned)
    else:
        allowed = nbs.id_for_cid in user.nbs_access
    if not allowed:
        raise ForbiddenError("NBS not allowed")

    return NBSResponse.model_validate({"nbs": nbs})


@router.put("/{id}/authorized-group-id")
@inject
def set_authorized_group_id(
    id: Annotated[int, Path(gt=0)],
    body: NBSAuthorizedGroupIdRequestModel,
    nbs_repository: Annotated[
        NBSRepository, Depends(Provide[Container.nbs_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    nbs_access_service: Annotated[
        NBSAccessService, Depends(Provide[Container.nbs_access_service])
    ],
) -> NBSResponse:
    # raises 404 for an unknown NBS and 403 without a grant for it
    nbs_access = nbs_access_service.get_access(user=security.get_user(), nbs_id=id)
    # PIs and PCs are restricted to the subtrees of their authorized groups.
    if nbs_access.authorized_group_ids is not None:
        raise ForbiddenError("Restricted users may not change the NBS")
    stored = nbs_repository.find(id=nbs_access.nbs_id)
    assert stored is not None

    stored.authorized_group_id = body.authorized_group_id
    saved = nbs_repository.save(entity=stored)
    return NBSResponse.model_validate({"nbs": saved})
