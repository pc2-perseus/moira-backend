from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from moira.features.api_keys.auth import ApiKeyScope, get_api_key_scope
from moira.features.nbs.responsemodel import NBSListResponse, NBSResponse
from moira.features.nbs.service import NBSService, generate_nbs_service

router = APIRouter(prefix="/nbs", tags=["NBS"])


@router.get("")
def get_nbs(
    api_key_scope: Annotated[ApiKeyScope, Depends(get_api_key_scope)],
    nbs_service: Annotated[NBSService, Depends(generate_nbs_service)],
) -> NBSListResponse:
    return NBSListResponse(
        nbs=nbs_service.get_nbs_for_betreiberstandort(
            api_key_scope.betreiberstandort_id
        )
    )


@router.get("/{id}")
def get_nbs_by_id(
    id: int,
    api_key_scope: Annotated[ApiKeyScope, Depends(get_api_key_scope)],
    nbs_service: Annotated[NBSService, Depends(generate_nbs_service)],
) -> NBSResponse:
    # the NBS must be allowed to use the Betreiberstandort of the API key
    nbs = nbs_service.get_nbs_by_id_for_betreiberstandort(
        id, api_key_scope.betreiberstandort_id
    )
    if nbs is None:
        raise HTTPException(status_code=404, detail="NBS not found")
    return NBSResponse(nbs=nbs)
