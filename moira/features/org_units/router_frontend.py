from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from moira.features.org_units.datamodel import (
    NBS,
    BetreiberStandort,
    OrgUnit,
    ResearchUnit,
)
from moira.features.org_units.requestmodel import (
    OrgUnitRequestModel,
    ResearchUnitRequestModel,
)
from moira.features.org_units.service import OrgUnitService
from moira.features.security.user import UserScope, get_user_scope
from moira.internal.database import get_database_session

router = APIRouter(prefix="/org_data", tags=["Org Data"])


def generate_orgunit_service(
    db_session: Annotated[Session, Depends(get_database_session)],
) -> OrgUnitService:
    return OrgUnitService(db_session)


@router.get("/betreiberstandorte")
def get_betreiberstandorte_for_user(
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
) -> list[BetreiberStandort]:
    betreiberstandorte = orgunit_service.get_betreiberstandorte(
        user_scope.betreiberstandort_ids
    )
    return betreiberstandorte


@router.get("/nbs")
def get_nbs_for_user(
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
) -> NBS:
    nbs = orgunit_service.get_nbs(user_scope.nbs_id)
    if nbs is None:
        raise HTTPException(status_code=404, detail="NBS not found")
    return nbs


@router.get("/org_units")
def get_org_units_for_nbs_of_user(
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
) -> list[OrgUnit]:
    org_units = orgunit_service.get_org_units_for_nbs(user_scope.nbs_id)
    return org_units


@router.get("/org_units/{org_unit_id}/research_units")
def get_research_units_for_org_unit(
    org_unit_id: int,
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
) -> list[ResearchUnit]:
    # the org unit must belong to the NBS of the user
    org_unit = orgunit_service.get_org_unit(org_unit_id, user_scope.nbs_id)
    if org_unit is None:
        raise HTTPException(status_code=404, detail="Org unit not found")
    research_units = orgunit_service.get_research_units_for_org_unit(org_unit_id)
    return research_units


@router.post("/org_units")
def create_orgunit(
    org_unit: OrgUnitRequestModel,
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
):
    # check if parent exists
    if org_unit.parent_id is not None:
        parent = orgunit_service.get_org_unit(org_unit.parent_id, user_scope.nbs_id)
        if parent is None:
            raise HTTPException(status_code=404, detail="Parent org unit not found")

    org_unit_db = OrgUnit.model_validate(org_unit, update={"nbs_id": user_scope.nbs_id})
    return orgunit_service.create_org_unit(org_unit_db)


@router.post("/org_units/research_units")
def create_research_unit(
    research_unit: ResearchUnitRequestModel,
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
):
    # check if parent exists and belongs to the NBS of the user
    if research_unit.parent_id is not None:
        parent = orgunit_service.get_org_unit(
            research_unit.parent_id, user_scope.nbs_id
        )
        if parent is None:
            raise HTTPException(status_code=404, detail="Parent org unit not found")

    research_unit_db = ResearchUnit.model_validate(
        research_unit, update={"nbs_id": user_scope.nbs_id}
    )
    return orgunit_service.create_research_unit(research_unit_db)
