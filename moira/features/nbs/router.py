from typing import Annotated

from fastapi import APIRouter, Depends

from moira.features.nbs.responsemodel import NBSListResponse
from moira.features.nbs.service import NBSService, generate_nbs_service
from moira.features.security.user import User, get_current_user

router = APIRouter(prefix="/nbs", tags=["NBS"])


@router.get("")
def get_nbs_for_user(
    user: Annotated[User, Depends(get_current_user)],
    nbs_service: Annotated[NBSService, Depends(generate_nbs_service)],
) -> NBSListResponse:
    return NBSListResponse(nbs=nbs_service.get_nbs_for_user_access(user.nbs_access))
