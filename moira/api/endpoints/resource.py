from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, HTTPException, Path, Query

from moira.container import Container
from moira.models import Resource
from moira.repositories.resource import ResourceRepository
from moira.schemas import (
    ResourceRequestModel,
    ResourceResponse,
    ResourcesResponse,
)
from moira.services import ResourceAccessService, Security, ValidationService
from moira.services.validation.resource import ResourceValidation

router = APIRouter(prefix="/resource", tags=["Resource"])


@router.get("")
@inject
def get_resources(
    resource_repository: Annotated[
        ResourceRepository, Depends(Provide[Container.resource_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    resource_access_service: Annotated[
        ResourceAccessService, Depends(Provide[Container.resource_access_service])
    ],
    # only required for NBS users, a Betreiberstandort always gets its own resources
    nbs_id: Annotated[int | None, Query(gt=0)] = None,
) -> ResourcesResponse:
    betreiberstandort_ids = resource_access_service.get_readable_betreiberstandort_ids(
        user=security.get_user(), nbs_id=nbs_id
    )

    return ResourcesResponse.model_validate(
        {
            "resources": resource_repository.find_by(
                betreiberstandort_ids=betreiberstandort_ids
            )
        }
    )


@router.get("/{id}")
@inject
def get_resource(
    id: Annotated[int, Path(gt=0)],
    resource_repository: Annotated[
        ResourceRepository, Depends(Provide[Container.resource_repository])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    resource_access_service: Annotated[
        ResourceAccessService, Depends(Provide[Container.resource_access_service])
    ],
    nbs_id: Annotated[int | None, Query(gt=0)] = None,
) -> ResourceResponse:
    betreiberstandort_ids = resource_access_service.get_readable_betreiberstandort_ids(
        user=security.get_user(), nbs_id=nbs_id
    )
    resource = resource_repository.find(id=id)
    if resource is None or resource.betreiberstandort_id not in betreiberstandort_ids:
        raise HTTPException(status_code=404, detail="Resource not found")
    return ResourceResponse.model_validate({"resource": resource})


@router.post("")
@inject
def create_resource(
    resource: ResourceRequestModel,
    resource_repository: Annotated[
        ResourceRepository, Depends(Provide[Container.resource_repository])
    ],
    validation_service: Annotated[
        ValidationService[ResourceValidation],
        Depends(Provide[Container.resource_validator]),
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    resource_access_service: Annotated[
        ResourceAccessService, Depends(Provide[Container.resource_access_service])
    ],
) -> ResourceResponse:
    betreiberstandort_id = resource_access_service.get_writable_betreiberstandort_id(
        user=security.get_user()
    )
    validation_service.validate(
        value=ResourceValidation(
            betreiberstandort_id=betreiberstandort_id, short_code=resource.short_code
        )
    )
    saved = resource_repository.save(
        entity=Resource.model_validate(
            resource, update={"betreiberstandort_id": betreiberstandort_id}
        )
    )
    return ResourceResponse.model_validate({"resource": saved})


@router.put("/{id}")
@inject
def update_resource(
    id: Annotated[int, Path(gt=0)],
    resource: ResourceRequestModel,
    resource_repository: Annotated[
        ResourceRepository, Depends(Provide[Container.resource_repository])
    ],
    validation_service: Annotated[
        ValidationService[ResourceValidation],
        Depends(Provide[Container.resource_validator]),
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    resource_access_service: Annotated[
        ResourceAccessService, Depends(Provide[Container.resource_access_service])
    ],
) -> ResourceResponse:
    betreiberstandort_id = resource_access_service.get_writable_betreiberstandort_id(
        user=security.get_user()
    )
    stored = resource_repository.find(id=id)
    if stored is None or stored.betreiberstandort_id != betreiberstandort_id:
        raise HTTPException(status_code=404, detail="Resource not found")
    validation_service.validate(
        value=ResourceValidation(
            betreiberstandort_id=betreiberstandort_id,
            short_code=resource.short_code,
            resource_id=id,
        )
    )
    stored.sqlmodel_update(resource.model_dump())
    saved = resource_repository.save(entity=stored)
    return ResourceResponse.model_validate({"resource": saved})
