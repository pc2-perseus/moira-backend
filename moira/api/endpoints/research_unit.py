from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response

from moira.container import Container
from moira.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from moira.models import ResearchUnit
from moira.repositories.research_unit import ResearchUnitRepository
from moira.schemas import (
    ResearchUnitRequestModel,
    ResearchUnitResponse,
    ResearchUnitsResponse,
    ResearchUnitUpdateModel,
    UnitAccess,
    User,
)
from moira.services import (
    SettingsService,
    UnitAccessService,
    ValidationService,
)
from moira.services.validation import ParentValidation, UnitShortCodeValidation

router = APIRouter(prefix="/research-unit", tags=["Research Unit"])


def _check_parent_allowed(access: UnitAccess, parent_id: int | None) -> None:
    if not access.allows_research_unit(parent_id):
        raise ValidationError("Parent org unit not found")


@router.get("")
@inject
def get_research_units_for_nbs_of_user(
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.repositories.research_unit])
    ],
    user: Annotated[User, Depends(Provide[Container.services.current_user])],
    unit_access_service: Annotated[
        UnitAccessService, Depends(Provide[Container.unit_access_service])
    ],
    nbs_id: Annotated[int, Query(gt=0)],
) -> ResearchUnitsResponse:
    access = unit_access_service.get_access(user=user, nbs_id=nbs_id)

    return ResearchUnitsResponse.model_validate(
        {
            "research_units": research_unit_repository.find_by(
                nbs_id=access.nbs_id, parent_ids=access.org_unit_ids
            )
        }
    )


@router.get("/{id}")
@inject
def get_research_unit(
    id: Annotated[int, Path(gt=0)],
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.repositories.research_unit])
    ],
    user: Annotated[User, Depends(Provide[Container.services.current_user])],
    unit_access_service: Annotated[
        UnitAccessService, Depends(Provide[Container.unit_access_service])
    ],
) -> ResearchUnitResponse:
    unit = research_unit_repository.find(id=id)
    if unit is None:
        raise NotFoundError("Research unit not found")
    access = unit_access_service.get_access(user=user, nbs_id=unit.nbs_id)
    if not access.allows_research_unit(unit.parent_id):
        raise NotFoundError("Research unit not found")

    return ResearchUnitResponse.model_validate({"research_unit": unit})


@router.post("")
@inject
def create_research_unit(
    research_unit: ResearchUnitRequestModel,
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.repositories.research_unit])
    ],
    validation_service: Annotated[
        ValidationService[ParentValidation],
        Depends(Provide[Container.org_unit_validator]),
    ],
    short_code_validator: Annotated[
        ValidationService[UnitShortCodeValidation],
        Depends(Provide[Container.unit_short_code_validator]),
    ],
    user: Annotated[User, Depends(Provide[Container.services.current_user])],
    unit_access_service: Annotated[
        UnitAccessService, Depends(Provide[Container.unit_access_service])
    ],
    nbs_id: Annotated[int, Query(gt=0)],
) -> ResearchUnitResponse:
    access = unit_access_service.get_access(user=user, nbs_id=nbs_id)
    _check_parent_allowed(access, research_unit.parent_id)
    validation_service.validate(
        value=ParentValidation(parent_id=research_unit.parent_id, nbs_id=access.nbs_id)
    )
    short_code_validator.validate(
        value=UnitShortCodeValidation(
            nbs_id=access.nbs_id, short_code=research_unit.short_code
        )
    )
    saved = research_unit_repository.save(
        entity=ResearchUnit.model_validate(
            research_unit, update={"nbs_id": access.nbs_id}
        )
    )

    return ResearchUnitResponse.model_validate({"research_unit": saved})


@router.delete("/{id}", status_code=204)
@inject
def delete_research_unit(
    id: Annotated[int, Path(gt=0)],
    settings: Annotated[SettingsService, Depends(Provide[Container.services.settings])],
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.repositories.research_unit])
    ],
    user: Annotated[User, Depends(Provide[Container.services.current_user])],
    unit_access_service: Annotated[
        UnitAccessService, Depends(Provide[Container.unit_access_service])
    ],
    nbs_id: Annotated[int, Query(gt=0)],
) -> Response:
    if not settings.get(env="UNIT_DELETION_ENABLED"):
        raise ForbiddenError("Deleting units is disabled")
    access = unit_access_service.get_access(user=user, nbs_id=nbs_id)
    stored = research_unit_repository.find(id=id)

    if (
        stored is None
        or stored.nbs_id != access.nbs_id
        or not access.allows_research_unit(stored.parent_id)
    ):
        raise NotFoundError("Research unit not found")

    research_unit_repository.delete(entity=stored)

    return Response(status_code=204)


@router.put("/{id}")
@inject
def update_research_unit(
    id: Annotated[int, Path(gt=0)],
    research_unit: ResearchUnitUpdateModel,
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.repositories.research_unit])
    ],
    validation_service: Annotated[
        ValidationService[ParentValidation],
        Depends(Provide[Container.org_unit_validator]),
    ],
    user: Annotated[User, Depends(Provide[Container.services.current_user])],
    unit_access_service: Annotated[
        UnitAccessService, Depends(Provide[Container.unit_access_service])
    ],
    nbs_id: Annotated[int, Query(gt=0)],
) -> ResearchUnitResponse:
    access = unit_access_service.get_access(user=user, nbs_id=nbs_id)
    stored = research_unit_repository.find(id=id)
    if (
        stored is None
        or stored.nbs_id != access.nbs_id
        or not access.allows_research_unit(stored.parent_id)
    ):
        raise HTTPException(status_code=404, detail="Research unit not found")
    if research_unit.parent_id != stored.parent_id:
        _check_parent_allowed(access, research_unit.parent_id)
    validation_service.validate(
        value=ParentValidation(parent_id=research_unit.parent_id, nbs_id=access.nbs_id)
    )
    stored.sqlmodel_update(research_unit.model_dump())
    saved = research_unit_repository.save(entity=stored)

    return ResearchUnitResponse.model_validate({"research_unit": saved})
