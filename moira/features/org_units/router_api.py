from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from moira.features.api_keys.auth import ApiKeyScope, get_api_key_scope
from moira.features.org_units.datamodel import NBS
from moira.features.org_units.service import OrgUnitService
from moira.internal.database import get_database_session

router = APIRouter(prefix="/org_data", tags=["Org Data"])


def generate_orgunit_service(
    db_session: Annotated[Session, Depends(get_database_session)],
) -> OrgUnitService:
    return OrgUnitService(db_session)


# ein Betreiberstandort darf jede Orgunit und ResearchUnit sehen, die einem NBS zugeordnet ist, mit dem er eine Verbindung hat


@router.get("/nbs")
def get_nbs(
    api_key_scope: Annotated[ApiKeyScope, Depends(get_api_key_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
) -> list[NBS]:
    return orgunit_service.get_nbs_for_betreiberstandort(
        api_key_scope.betreiberstandort_id
    )


@router.get("/nbs/{id}")
def get_nbs_by_id(
    id: int,
    api_key_scope: Annotated[ApiKeyScope, Depends(get_api_key_scope)],
    orgunit_service: Annotated[OrgUnitService, Depends(generate_orgunit_service)],
) -> NBS:
    # the NBS must be allowed to use the Betreiberstandort of the API key
    nbs = orgunit_service.get_nbs_by_id_for_betreiberstandort(
        id, api_key_scope.betreiberstandort_id
    )
    if nbs is None:
        raise HTTPException(status_code=404, detail="NBS not found")
    return nbs
