from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response

from moira.container import Container
from moira.core.exceptions import ForbiddenError, ValidationError
from moira.models import OrgUnit
from moira.repositories.org_unit import OrgUnitRepository
from moira.repositories.research_unit import ResearchUnitRepository
from moira.schemas import (
    OrgUnitRequestModel,
    OrgUnitResponse,
    OrgUnitsResponse,
    OrgUnitUpdateModel,
    ResearchUnitsResponse,
    UnitAccess,
    User,
)
from moira.services import (
    SettingsService,
    UnitAccessService,
    ValidationService,
)
from moira.services.validation import ParentValidation, UnitShortCodeValidation

router = APIRouter(prefix="/org-unit", tags=["Org Unit"])


def _check_parent_allowed(access: UnitAccess, parent_id: int | None) -> None:
    # same message as ParentScopeValidator, so the existence of units stays hidden
    if not access.allows_org_unit(parent_id):
        raise ValidationError("Parent org unit not found")


@router.get("")
@inject
def get_org_units_for_nbs_of_user(
    org_unit_repository: Annotated[
        OrgUnitRepository, Depends(Provide[Container.repositories.org_unit])
    ],
    user: Annotated[User, Depends(Provide[Container.services.current_user])],
    unit_access_service: Annotated[
        UnitAccessService, Depends(Provide[Container.unit_access_service])
    ],
    nbs_id: Annotated[int, Query(gt=0)],
) -> OrgUnitsResponse:
    access = unit_access_service.get_access(user=user, nbs_id=nbs_id)

    return OrgUnitsResponse.model_validate(
        {
            "org_units": org_unit_repository.find_by(
                nbs_id=access.nbs_id, ids=access.org_unit_ids
            )
        }
    )


@router.get("/{id}")
@inject
def get_org_unit(
    id: Annotated[int, Path(gt=0)],
    org_unit_repository: Annotated[
        OrgUnitRepository, Depends(Provide[Container.repositories.org_unit])
    ],
    user: Annotated[User, Depends(Provide[Container.services.current_user])],
    unit_access_service: Annotated[
        UnitAccessService, Depends(Provide[Container.unit_access_service])
    ],
) -> OrgUnitResponse:
    unit = org_unit_repository.find(id=id)
    if unit is None:
        raise HTTPException(status_code=404, detail="Org unit not found")
    access = unit_access_service.get_access(user=user, nbs_id=unit.nbs_id)
    if not access.allows_org_unit(unit.id):
        raise HTTPException(status_code=404, detail="Org unit not found")

    return OrgUnitResponse.model_validate({"org_unit": unit})


@router.get("/{id}/research-units")
@inject
def get_research_units_for_org_unit(
    id: Annotated[int, Path(gt=0)],
    org_unit_repository: Annotated[
        OrgUnitRepository, Depends(Provide[Container.repositories.org_unit])
    ],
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
    org_unit = org_unit_repository.find(id=id)
    if (
        org_unit is None
        or org_unit.nbs_id != access.nbs_id
        or not access.allows_org_unit(id)
    ):
        raise HTTPException(status_code=404, detail="Org unit not found")
    return ResearchUnitsResponse.model_validate(
        {
            "research_units": research_unit_repository.find_by(
                parent_id=id, nbs_id=access.nbs_id
            )
        }
    )


@router.post("")
@inject
def create_orgunit(
    org_unit: OrgUnitRequestModel,
    org_unit_repository: Annotated[
        OrgUnitRepository, Depends(Provide[Container.repositories.org_unit])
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
) -> OrgUnitResponse:
    access = unit_access_service.get_access(user=user, nbs_id=nbs_id)
    _check_parent_allowed(access, org_unit.parent_id)
    validation_service.validate(
        value=ParentValidation(parent_id=org_unit.parent_id, nbs_id=access.nbs_id)
    )
    short_code_validator.validate(
        value=UnitShortCodeValidation(
            nbs_id=access.nbs_id, short_code=org_unit.short_code
        )
    )
    saved = org_unit_repository.save(
        entity=OrgUnit.model_validate(org_unit, update={"nbs_id": access.nbs_id})
    )
    return OrgUnitResponse.model_validate({"org_unit": saved})


@router.delete("/{id}", status_code=204)
@inject
def delete_org_unit(
    id: Annotated[int, Path(gt=0)],
    settings: Annotated[SettingsService, Depends(Provide[Container.services.settings])],
    org_unit_repository: Annotated[
        OrgUnitRepository, Depends(Provide[Container.repositories.org_unit])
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
    stored = org_unit_repository.find(id=id)

    if (
        stored is None
        or stored.nbs_id != access.nbs_id
        or not access.allows_org_unit(id)
    ):
        raise HTTPException(status_code=404, detail="Org unit not found")

    org_unit_repository.delete(entity=stored)

    return Response(status_code=204)


@router.put("/{id}")
@inject
def update_org_unit(
    id: Annotated[int, Path(gt=0)],
    org_unit: OrgUnitUpdateModel,
    org_unit_repository: Annotated[
        OrgUnitRepository, Depends(Provide[Container.repositories.org_unit])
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
) -> OrgUnitResponse:
    access = unit_access_service.get_access(user=user, nbs_id=nbs_id)
    stored = org_unit_repository.find(id=id)
    if (
        stored is None
        or stored.nbs_id != access.nbs_id
        or not access.allows_org_unit(id)
    ):
        raise HTTPException(status_code=404, detail="Org unit not found")
    # a unit may keep its parent, but only be moved to a parent the user may access
    if org_unit.parent_id != stored.parent_id:
        _check_parent_allowed(access, org_unit.parent_id)
    validation_service.validate(
        value=ParentValidation(
            parent_id=org_unit.parent_id, nbs_id=access.nbs_id, org_unit_id=id
        )
    )
    stored.sqlmodel_update(org_unit.model_dump())
    saved = org_unit_repository.save(entity=stored)
    return OrgUnitResponse.model_validate({"org_unit": saved})
