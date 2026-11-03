from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, HTTPException, Path, Query

from moira.container import Container
from moira.models import NBSContingent
from moira.repositories.nbs_contingent import NBSContingentRepository
from moira.schemas import (
    NBSContingentRequestModel,
    NBSContingentResponse,
    NBSContingentsResponse,
)
from moira.services import ResourceAccessService, Security, ValidationService
from moira.services.validation.nbs_contingent import NBSContingentValidation

router = APIRouter(prefix="/nbs-contingent", tags=["NBSContingent"])


@router.get("")
@inject
def get_nbs_contingents(
    nbs_contingent_repository: Annotated[
        NBSContingentRepository, Depends(Provide[Container.nbs_contingent_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    resource_access_service: Annotated[
        ResourceAccessService, Depends(Provide[Container.resource_access_service])
    ],
    # required for NBS users, optional filter for a Betreiberstandort
    nbs_id: Annotated[int | None, Query(gt=0)] = None,
) -> NBSContingentsResponse:
    betreiberstandort_ids = resource_access_service.get_readable_betreiberstandort_ids(
        user=security.get_user(), nbs_id=nbs_id
    )

    return NBSContingentsResponse.model_validate(
        {
            "nbs_contingents": nbs_contingent_repository.find_by(
                betreiberstandort_ids=betreiberstandort_ids, nbs_id=nbs_id
            )
        }
    )


@router.get("/{id}")
@inject
def get_nbs_contingent(
    id: Annotated[int, Path(gt=0)],
    nbs_contingent_repository: Annotated[
        NBSContingentRepository, Depends(Provide[Container.nbs_contingent_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    resource_access_service: Annotated[
        ResourceAccessService, Depends(Provide[Container.resource_access_service])
    ],
    nbs_id: Annotated[int | None, Query(gt=0)] = None,
) -> NBSContingentResponse:
    betreiberstandort_ids = resource_access_service.get_readable_betreiberstandort_ids(
        user=security.get_user(), nbs_id=nbs_id
    )
    nbs_contingent = nbs_contingent_repository.find(id=id)
    if (
        nbs_contingent is None
        or nbs_contingent.betreiberstandort_id not in betreiberstandort_ids
        or (nbs_id is not None and nbs_contingent.nbs_id != nbs_id)
    ):
        raise HTTPException(status_code=404, detail="NBSContingent not found")
    return NBSContingentResponse.model_validate({"nbs_contingent": nbs_contingent})


@router.post("")
@inject
def create_nbs_contingent(
    nbs_contingent: NBSContingentRequestModel,
    nbs_contingent_repository: Annotated[
        NBSContingentRepository, Depends(Provide[Container.nbs_contingent_repository])
    ],
    validation_service: Annotated[
        ValidationService[NBSContingentValidation],
        Depends(Provide[Container.nbs_contingent_validator]),
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    resource_access_service: Annotated[
        ResourceAccessService, Depends(Provide[Container.resource_access_service])
    ],
) -> NBSContingentResponse:
    betreiberstandort_id = resource_access_service.get_writable_betreiberstandort_id(
        user=security.get_user()
    )
    validation_service.validate(
        value=NBSContingentValidation(
            betreiberstandort_id=betreiberstandort_id,
            nbs_id=nbs_contingent.nbs_id,
            resource_id=nbs_contingent.resource_id,
        )
    )
    saved = nbs_contingent_repository.save(
        entity=NBSContingent.model_validate(
            nbs_contingent, update={"betreiberstandort_id": betreiberstandort_id}
        )
    )
    return NBSContingentResponse.model_validate({"nbs_contingent": saved})


@router.put("/{id}")
@inject
def update_nbs_contingent(
    id: Annotated[int, Path(gt=0)],
    nbs_contingent: NBSContingentRequestModel,
    nbs_contingent_repository: Annotated[
        NBSContingentRepository, Depends(Provide[Container.nbs_contingent_repository])
    ],
    validation_service: Annotated[
        ValidationService[NBSContingentValidation],
        Depends(Provide[Container.nbs_contingent_validator]),
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    resource_access_service: Annotated[
        ResourceAccessService, Depends(Provide[Container.resource_access_service])
    ],
) -> NBSContingentResponse:
    betreiberstandort_id = resource_access_service.get_writable_betreiberstandort_id(
        user=security.get_user()
    )
    stored = nbs_contingent_repository.find(id=id)
    if stored is None or stored.betreiberstandort_id != betreiberstandort_id:
        raise HTTPException(status_code=404, detail="NBSContingent not found")
    validation_service.validate(
        value=NBSContingentValidation(
            betreiberstandort_id=betreiberstandort_id,
            nbs_id=nbs_contingent.nbs_id,
            resource_id=nbs_contingent.resource_id,
            stored=stored,
            value=nbs_contingent.value,
            start_date=nbs_contingent.start_date,
            end_date=nbs_contingent.end_date,
        )
    )
    stored.sqlmodel_update(nbs_contingent.model_dump())
    saved = nbs_contingent_repository.save(entity=stored)
    return NBSContingentResponse.model_validate({"nbs_contingent": saved})
