from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session

from moira.features.org_units.datamodel import (
    NBS,
    BetreiberStandort,
    OrgUnit,
    ResearchUnit,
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


def get_nbs_for_user(user_scope: Annotated[UserScope, Depends(get_user_scope)]) -> NBS:
    pass


def get_org_units_for_nbs_of_user(
    user_scope: Annotated[UserScope, Depends(get_user_scope)],
) -> list[OrgUnit]:
    pass


def get_research_units_for_org_unit(
    org_unit_id: int, user_scope: Annotated[UserScope, Depends(get_user_scope)]
) -> list[ResearchUnit]:
    pass
