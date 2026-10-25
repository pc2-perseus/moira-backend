from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, HTTPException
from fastapi import Security as FastAPISecurity
from fastapi.security import HTTPAuthorizationCredentials

from moira.api.header import jwt_bearer, jwt_cookie
from moira.container import Container
from moira.core.exceptions import UnauthorizedError
from moira.repositories.nbs import NBSRepository
from moira.schemas import NBSListResponse
from moira.services import Security

router = APIRouter(prefix="/nbs", tags=["NBS"])


@router.get("")
@inject
def get(
    nbs_repository: Annotated[
        NBSRepository, Depends(Provide[Container.nbs_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    _bearer: Annotated[
        HTTPAuthorizationCredentials | None, FastAPISecurity(jwt_bearer)
    ],
    _cookie: Annotated[str | None, FastAPISecurity(jwt_cookie)],
) -> NBSListResponse:
    try:
        user = security.get_user()

        return NBSListResponse.model_validate(
            {"nbs": nbs_repository.find_by(codes=user.nbs_access)}
        )
    except UnauthorizedError as error:
        raise HTTPException(
            status_code=401, detail=str(error), headers={"WWW-Authenticate": "Bearer"}
        ) from error
