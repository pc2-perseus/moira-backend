from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from moira.features.org_units.datamodel import OrgUnit
from moira.features.org_units.requestmodel import OrgUnitRequestModel
from moira.features.org_units.responsemodel import OrgUnitResponse, OrgUnitsResponse
from moira.features.org_units.service import OrgUnitService, generate_orgunit_service
from moira.features.research_units.responsemodel import ResearchUnitsResponse
from moira.features.research_units.service import (
    ResearchUnitService,
    generate_researchunit_service,
)
from moira.features.security.user import UserScope, get_user_scope

router = APIRouter(prefix="/org-unit", tags=["Org Unit"])


@router.get("")
def get_org_units_for_nbs_of_user(
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
) -> OrgUnitsResponse:
    org_units = orgunit_service.get_org_unit_trees(user_scope.nbs_id)
    return OrgUnitsResponse(org_units=org_units)


@router.get("/{id}/research-units")
def get_research_units_for_org_unit(
    id: int,
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
    researchunit_service: Annotated[
        ResearchUnitService, Depends(generate_researchunit_service)
    ],
) -> ResearchUnitsResponse:
    # the org unit must belong to the NBS of the user
    org_unit = orgunit_service.get_org_unit(id, user_scope.nbs_id)
    if org_unit is None:
        raise HTTPException(status_code=404, detail="Org unit not found")
    research_units = researchunit_service.get_research_units_for_org_unit(
        id, user_scope.nbs_id
    )
    return ResearchUnitsResponse(research_units=research_units)


@router.post("")
def create_orgunit(
    org_unit: OrgUnitRequestModel,
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
) -> OrgUnitResponse:
    # check if parent exists
    if org_unit.parent_id is not None:
        parent = orgunit_service.get_org_unit(org_unit.parent_id, user_scope.nbs_id)
        if parent is None:
            raise HTTPException(status_code=404, detail="Parent org unit not found")

    org_unit_db = OrgUnit.model_validate(org_unit, update={"nbs_id": user_scope.nbs_id})
    saved = orgunit_service.create_org_unit(org_unit_db)
    return OrgUnitResponse(org_unit=orgunit_service.get_org_unit_tree(saved))


@router.put("/{id}")
def update_org_unit(
    id: int,
    org_unit: OrgUnitRequestModel,
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
) -> OrgUnitResponse:
    # the org unit must belong to the NBS of the user
    org_unit_db = orgunit_service.get_org_unit(id, user_scope.nbs_id)
    if org_unit_db is None:
        raise HTTPException(status_code=404, detail="Org unit not found")

    # check if parent exists and belongs to the NBS of the user
    if org_unit.parent_id is not None:
        if org_unit.parent_id == id:
            raise HTTPException(
                status_code=400, detail="Org unit cannot be its own parent"
            )
        parent = orgunit_service.get_org_unit(org_unit.parent_id, user_scope.nbs_id)
        if parent is None:
            raise HTTPException(status_code=404, detail="Parent org unit not found")

        if orgunit_service.parent_creates_cycle(
            id, org_unit.parent_id, user_scope.nbs_id
        ):
            raise HTTPException(
                status_code=400, detail="Org unit parent would create a cycle"
            )

    saved = orgunit_service.update_org_unit(org_unit_db, org_unit.model_dump())
    return OrgUnitResponse(org_unit=orgunit_service.get_org_unit_tree(saved))
