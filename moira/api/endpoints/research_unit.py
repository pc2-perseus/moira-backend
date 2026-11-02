from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response

from moira.container import Container
from moira.core.exceptions import NotFoundError
from moira.models import ResearchUnit
from moira.repositories.research_unit import ResearchUnitRepository
from moira.schemas import (
    ResearchUnitRequestModel,
    ResearchUnitResponse,
    ResearchUnitsResponse,
)
from moira.services import NBSAccessService, Security, ValidationService
from moira.services.validation import ParentValidation

router = APIRouter(prefix="/research-unit", tags=["Research Unit"])


@router.get("")
@inject
def get_research_units_for_nbs_of_user(
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.research_unit_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    nbs_access_service: Annotated[
        NBSAccessService, Depends(Provide[Container.nbs_access_service])
    ],
    nbs_id: Annotated[int, Query(gt=0)],
) -> ResearchUnitsResponse:
    nbs_access = nbs_access_service.get_access(user=security.get_user(), nbs_id=nbs_id)

    return ResearchUnitsResponse.model_validate(
        {"research_units": research_unit_repository.find_by(nbs_id=nbs_access.nbs_id)}
    )


@router.get("/{id}")
@inject
def get_research_unit(
    id: Annotated[int, Path(gt=0)],
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.research_unit_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    nbs_access_service: Annotated[
        NBSAccessService, Depends(Provide[Container.nbs_access_service])
    ],
) -> ResearchUnitResponse:
    user = security.get_user()
    unit = research_unit_repository.find(id=id)
    if unit is None:
        raise NotFoundError("Research unit not found")
    nbs_access_service.get_access(user=user, nbs_id=unit.nbs_id)

    return ResearchUnitResponse.model_validate({"research_unit": unit})


@router.post("")
@inject
def create_research_unit(
    research_unit: ResearchUnitRequestModel,
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.research_unit_repository])
    ],
    validation_service: Annotated[
        ValidationService[ParentValidation],
        Depends(Provide[Container.org_unit_validator]),
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    nbs_access_service: Annotated[
        NBSAccessService, Depends(Provide[Container.nbs_access_service])
    ],
    nbs_id: Annotated[int, Query(gt=0)],
) -> ResearchUnitResponse:
    nbs_access = nbs_access_service.get_access(user=security.get_user(), nbs_id=nbs_id)
    validation_service.validate(
        value=ParentValidation(
            parent_id=research_unit.parent_id, nbs_id=nbs_access.nbs_id
        )
    )
    saved = research_unit_repository.save(
        entity=ResearchUnit.model_validate(
            research_unit, update={"nbs_id": nbs_access.nbs_id}
        )
    )

    return ResearchUnitResponse.model_validate({"research_unit": saved})


@router.delete("/{id}", status_code=204)
@inject
def delete_research_unit(
    id: Annotated[int, Path(gt=0)],
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.research_unit_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    nbs_access_service: Annotated[
        NBSAccessService, Depends(Provide[Container.nbs_access_service])
    ],
    nbs_id: Annotated[int, Query(gt=0)],
) -> Response:
    nbs_access = nbs_access_service.get_access(user=security.get_user(), nbs_id=nbs_id)
    stored = research_unit_repository.find(id=id)

    if stored is None or stored.nbs_id != nbs_access.nbs_id:
        raise NotFoundError("Research unit not found")

    research_unit_repository.delete(entity=stored)

    return Response(status_code=204)


@router.put("/{id}")
@inject
def update_research_unit(
    id: Annotated[int, Path(gt=0)],
    research_unit: ResearchUnitRequestModel,
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.research_unit_repository])
    ],
    validation_service: Annotated[
        ValidationService[ParentValidation],
        Depends(Provide[Container.org_unit_validator]),
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    nbs_access_service: Annotated[
        NBSAccessService, Depends(Provide[Container.nbs_access_service])
    ],
    nbs_id: Annotated[int, Query(gt=0)],
) -> ResearchUnitResponse:
    nbs_access = nbs_access_service.get_access(user=security.get_user(), nbs_id=nbs_id)
    stored = research_unit_repository.find(id=id)
    if stored is None or stored.nbs_id != nbs_access.nbs_id:
        raise HTTPException(status_code=404, detail="Research unit not found")
    validation_service.validate(
        value=ParentValidation(
            parent_id=research_unit.parent_id, nbs_id=nbs_access.nbs_id
        )
    )
    stored.sqlmodel_update(research_unit.model_dump())
    saved = research_unit_repository.save(entity=stored)

    return ResearchUnitResponse.model_validate({"research_unit": saved})
