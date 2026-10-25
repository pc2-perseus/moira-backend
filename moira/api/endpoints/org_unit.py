from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import Security as FastAPISecurity
from fastapi.security import HTTPAuthorizationCredentials

from moira.api.header import jwt_bearer, jwt_cookie
from moira.container import Container
from moira.core.exceptions import (
    ForbiddenError,
    InvalidOperationError,
    NotFoundError,
    UnauthorizedError,
)
from moira.models import OrgUnit
from moira.repositories.org_unit import OrgUnitRepository
from moira.repositories.research_unit import ResearchUnitRepository
from moira.schemas import (
    OrgUnitRequestModel,
    OrgUnitResponse,
    OrgUnitsResponse,
    ResearchUnitsResponse,
)
from moira.services import (
    NBSService,
    ParentValidationService,
    Security,
)

router = APIRouter(prefix="/org-unit", tags=["Org Unit"])


@router.get("")
@inject
def get_org_units_for_nbs_of_user(
    org_unit_repository: Annotated[
        OrgUnitRepository, Depends(Provide[Container.org_unit_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    _bearer: Annotated[
        HTTPAuthorizationCredentials | None, FastAPISecurity(jwt_bearer)
    ],
    _cookie: Annotated[str | None, FastAPISecurity(jwt_cookie)],
    nbs_service: Annotated[NBSService, Depends(Provide[Container.nbs_service])],
    nbs_id: Annotated[int, Query(gt=0)],
) -> OrgUnitsResponse:
    try:
        user_scope = nbs_service.get_user_scope(user=security.get_user(), nbs_id=nbs_id)

        return OrgUnitsResponse.model_validate(
            {"org_units": org_unit_repository.find_by(nbs_id=user_scope.nbs_id)}
        )
    except UnauthorizedError as error:
        raise HTTPException(
            status_code=401, detail=str(error), headers={"WWW-Authenticate": "Bearer"}
        ) from error
    except ForbiddenError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error


@router.get("/{id}/research-units")
@inject
def get_research_units_for_org_unit(
    id: int,
    org_unit_repository: Annotated[
        OrgUnitRepository, Depends(Provide[Container.org_unit_repository])
    ],
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.research_unit_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    _bearer: Annotated[
        HTTPAuthorizationCredentials | None, FastAPISecurity(jwt_bearer)
    ],
    _cookie: Annotated[str | None, FastAPISecurity(jwt_cookie)],
    nbs_service: Annotated[NBSService, Depends(Provide[Container.nbs_service])],
    nbs_id: Annotated[int, Query(gt=0)],
) -> ResearchUnitsResponse:
    try:
        user_scope = nbs_service.get_user_scope(user=security.get_user(), nbs_id=nbs_id)
        org_unit = org_unit_repository.find(id=id)
        if org_unit is None or org_unit.nbs_id != user_scope.nbs_id:
            raise HTTPException(status_code=404, detail="Org unit not found")
        return ResearchUnitsResponse.model_validate(
            {
                "research_units": research_unit_repository.find_by(
                    parent_id=id, nbs_id=user_scope.nbs_id
                )
            }
        )
    except UnauthorizedError as error:
        raise HTTPException(
            status_code=401, detail=str(error), headers={"WWW-Authenticate": "Bearer"}
        ) from error
    except ForbiddenError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error


@router.post("")
@inject
def create_orgunit(
    org_unit: OrgUnitRequestModel,
    org_unit_repository: Annotated[
        OrgUnitRepository, Depends(Provide[Container.org_unit_repository])
    ],
    parent_validation_service: Annotated[
        ParentValidationService, Depends(Provide[Container.parent_validation_service])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    _bearer: Annotated[
        HTTPAuthorizationCredentials | None, FastAPISecurity(jwt_bearer)
    ],
    _cookie: Annotated[str | None, FastAPISecurity(jwt_cookie)],
    nbs_service: Annotated[NBSService, Depends(Provide[Container.nbs_service])],
    nbs_id: Annotated[int, Query(gt=0)],
) -> OrgUnitResponse:
    try:
        user_scope = nbs_service.get_user_scope(user=security.get_user(), nbs_id=nbs_id)
        parent_validation_service.validate(
            parent_id=org_unit.parent_id, nbs_id=user_scope.nbs_id
        )
        saved = org_unit_repository.save(
            entity=OrgUnit.model_validate(
                org_unit, update={"nbs_id": user_scope.nbs_id}
            )
        )
        return OrgUnitResponse.model_validate({"org_unit": saved})
    except NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except UnauthorizedError as error:
        raise HTTPException(
            status_code=401, detail=str(error), headers={"WWW-Authenticate": "Bearer"}
        ) from error
    except ForbiddenError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error


@router.put("/{id}")
@inject
def update_org_unit(
    id: int,
    org_unit: OrgUnitRequestModel,
    org_unit_repository: Annotated[
        OrgUnitRepository, Depends(Provide[Container.org_unit_repository])
    ],
    parent_validation_service: Annotated[
        ParentValidationService, Depends(Provide[Container.parent_validation_service])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    _bearer: Annotated[
        HTTPAuthorizationCredentials | None, FastAPISecurity(jwt_bearer)
    ],
    _cookie: Annotated[str | None, FastAPISecurity(jwt_cookie)],
    nbs_service: Annotated[NBSService, Depends(Provide[Container.nbs_service])],
    nbs_id: Annotated[int, Query(gt=0)],
) -> OrgUnitResponse:
    try:
        user_scope = nbs_service.get_user_scope(user=security.get_user(), nbs_id=nbs_id)
        stored = org_unit_repository.find(id=id)
        if stored is None or stored.nbs_id != user_scope.nbs_id:
            raise HTTPException(status_code=404, detail="Org unit not found")
        parent_validation_service.validate(
            parent_id=org_unit.parent_id, nbs_id=user_scope.nbs_id, org_unit_id=id
        )
        stored.sqlmodel_update(org_unit.model_dump())
        saved = org_unit_repository.save(entity=stored)
        return OrgUnitResponse.model_validate({"org_unit": saved})
    except NotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except InvalidOperationError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except UnauthorizedError as error:
        raise HTTPException(
            status_code=401, detail=str(error), headers={"WWW-Authenticate": "Bearer"}
        ) from error
    except ForbiddenError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
