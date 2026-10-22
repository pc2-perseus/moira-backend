from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from moira.features.org_units.service import OrgUnitService, generate_orgunit_service
from moira.features.research_units.datamodel import ResearchUnit
from moira.features.research_units.requestmodel import ResearchUnitRequestModel
from moira.features.research_units.responsemodel import (
    ResearchUnitResponse,
    ResearchUnitsResponse,
)
from moira.features.research_units.service import (
    ResearchUnitService,
    generate_researchunit_service,
)
from moira.features.security.user import UserScope, get_user_scope

router = APIRouter(prefix="/research-unit", tags=["Research Unit"])


@router.get("")
def get_research_units_for_nbs_of_user(
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    researchunit_service: Annotated[
        ResearchUnitService, Depends(generate_researchunit_service)
    ],
) -> ResearchUnitsResponse:
    return ResearchUnitsResponse(
        research_units=researchunit_service.get_research_units_for_nbs(
            user_scope.nbs_id
        )
    )


@router.post("")
def create_research_unit(
    research_unit: ResearchUnitRequestModel,
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
    researchunit_service: Annotated[
        ResearchUnitService, Depends(generate_researchunit_service)
    ],
) -> ResearchUnitResponse:
    # check if parent exists and belongs to the NBS of the user
    parent = orgunit_service.get_org_unit(research_unit.parent_id, user_scope.nbs_id)
    if parent is None:
        raise HTTPException(status_code=404, detail="Parent org unit not found")

    research_unit_db = ResearchUnit.model_validate(
        research_unit, update={"nbs_id": user_scope.nbs_id}
    )
    return ResearchUnitResponse(
        research_unit=researchunit_service.create_research_unit(research_unit_db)
    )


@router.put("/{id}")
def update_research_unit(
    id: int,
    research_unit: ResearchUnitRequestModel,
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
    researchunit_service: Annotated[
        ResearchUnitService, Depends(generate_researchunit_service)
    ],
) -> ResearchUnitResponse:
    # the research unit must belong to the NBS of the user
    research_unit_db = researchunit_service.get_research_unit(id, user_scope.nbs_id)
    if research_unit_db is None:
        raise HTTPException(status_code=404, detail="Research unit not found")

    # check if parent exists and belongs to the NBS of the user
    parent = orgunit_service.get_org_unit(research_unit.parent_id, user_scope.nbs_id)
    if parent is None:
        raise HTTPException(status_code=404, detail="Parent org unit not found")

    return ResearchUnitResponse(
        research_unit=researchunit_service.update_research_unit(
            research_unit_db, research_unit.model_dump()
        )
    )
