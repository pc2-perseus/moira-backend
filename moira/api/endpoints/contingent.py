from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response

from moira.container import Container
from moira.core.exceptions import ValidationError
from moira.models import Contingent
from moira.repositories.contingent import ContingentRepository
from moira.repositories.nbs_contingent import NBSContingentRepository
from moira.repositories.research_unit import ResearchUnitRepository
from moira.schemas import (
    ContingentRead,
    ContingentRequestModel,
    ContingentResponse,
    ContingentsResponse,
    User,
)
from moira.services import (
    ContingentPhaseService,
    ContingentValueService,
    NBSAccessService,
    ResourceAccessService,
    Security,
    UnitAccessService,
    ValidationService,
)
from moira.services.contingent.time import as_utc
from moira.services.validation.contingent import ContingentValidation

router = APIRouter(prefix="/contingent", tags=["Contingent"])


def _to_reads(
    contingents: Sequence[Contingent], value_service: ContingentValueService
) -> list[ContingentRead]:
    values = value_service.absolute_values(contingents)
    return [
        ContingentRead.model_validate(
            {**contingent.model_dump(), "absolute_value": values[contingent.id]}
        )
        for contingent in contingents
        if contingent.id is not None
    ]


def _accessible_org_unit_ids(
    user: User, nbs_id: int | None, unit_access_service: UnitAccessService
) -> frozenset[int] | None:
    """None if the user may see all units, e.g. staff or a Betreiberstandort."""
    if user.betreiberstandort is not None or nbs_id is None:
        return None
    return unit_access_service.get_access(user=user, nbs_id=nbs_id).org_unit_ids


def _is_unit_accessible(
    contingent: Contingent, user: User, unit_access_service: UnitAccessService
) -> bool:
    if user.betreiberstandort is not None:
        return True
    access = unit_access_service.get_access(
        user=user, nbs_id=contingent.nbs_contingent.nbs_id
    )
    unit = contingent.research_unit if contingent.research_unit_id else None
    return access.allows_contingent(
        org_unit_id=contingent.org_unit_id,
        research_unit_parent_id=unit.parent_id if unit is not None else None,
    )


def _research_unit_parent_id(
    research_unit_id: int | None, repository: ResearchUnitRepository
) -> int | None:
    if research_unit_id is None:
        return None
    unit = repository.find(id=research_unit_id)
    return unit.parent_id if unit is not None else None


@router.get("")
@inject
def get_contingents(
    contingent_repository: Annotated[
        ContingentRepository, Depends(Provide[Container.contingent_repository])
    ],
    value_service: Annotated[
        ContingentValueService, Depends(Provide[Container.contingent_value_service])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    resource_access_service: Annotated[
        ResourceAccessService, Depends(Provide[Container.resource_access_service])
    ],
    unit_access_service: Annotated[
        UnitAccessService, Depends(Provide[Container.unit_access_service])
    ],
    # required for NBS users, optional filter for a Betreiberstandort
    nbs_id: Annotated[int | None, Query(gt=0)] = None,
    nbs_contingent_id: Annotated[int | None, Query(gt=0)] = None,
) -> ContingentsResponse:
    user = security.get_user()
    betreiberstandort_ids = resource_access_service.get_readable_betreiberstandort_ids(
        user=user, nbs_id=nbs_id
    )
    contingents = contingent_repository.find_by(
        betreiberstandort_ids=betreiberstandort_ids,
        nbs_id=nbs_id,
        nbs_contingent_id=nbs_contingent_id,
        within_org_unit_ids=_accessible_org_unit_ids(user, nbs_id, unit_access_service),
    )
    return ContingentsResponse.model_validate(
        {"contingents": _to_reads(contingents, value_service)}
    )


@router.get("/{id}")
@inject
def get_contingent(
    id: Annotated[int, Path(gt=0)],
    contingent_repository: Annotated[
        ContingentRepository, Depends(Provide[Container.contingent_repository])
    ],
    value_service: Annotated[
        ContingentValueService, Depends(Provide[Container.contingent_value_service])
    ],
    security: Annotated[Security, Depends(Provide[Container.security])],
    resource_access_service: Annotated[
        ResourceAccessService, Depends(Provide[Container.resource_access_service])
    ],
    unit_access_service: Annotated[
        UnitAccessService, Depends(Provide[Container.unit_access_service])
    ],
    nbs_id: Annotated[int | None, Query(gt=0)] = None,
) -> ContingentResponse:
    user = security.get_user()
    betreiberstandort_ids = resource_access_service.get_readable_betreiberstandort_ids(
        user=user, nbs_id=nbs_id
    )
    contingent = contingent_repository.find(id=id)
    if (
        contingent is None
        or contingent.nbs_contingent.betreiberstandort_id not in betreiberstandort_ids
        or (nbs_id is not None and contingent.nbs_contingent.nbs_id != nbs_id)
        or not _is_unit_accessible(contingent, user, unit_access_service)
    ):
        raise HTTPException(status_code=404, detail="Contingent not found")
    return ContingentResponse.model_validate(
        {"contingent": _to_reads([contingent], value_service)[0]}
    )


# New shares start tomorrow at the earliest. Posting again before a phase starts updates
# it in place; otherwise, a new phase preserves the running contingent until tomorrow.
@router.post("")
@inject
def create_contingent(
    contingent: ContingentRequestModel,
    nbs_contingent_repository: Annotated[
        NBSContingentRepository, Depends(Provide[Container.nbs_contingent_repository])
    ],
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.research_unit_repository])
    ],
    validation_service: Annotated[
        ValidationService[ContingentValidation],
        Depends(Provide[Container.contingent_validator]),
    ],
    phase_service: Annotated[
        ContingentPhaseService, Depends(Provide[Container.contingent_phase_service])
    ],
    value_service: Annotated[
        ContingentValueService, Depends(Provide[Container.contingent_value_service])
    ],
    clock: Annotated[Callable[[], datetime], Depends(Provide[Container.clock])],
    security: Annotated[Security, Depends(Provide[Container.security])],
    nbs_access_service: Annotated[
        NBSAccessService, Depends(Provide[Container.nbs_access_service])
    ],
    resource_access_service: Annotated[
        ResourceAccessService, Depends(Provide[Container.resource_access_service])
    ],
    unit_access_service: Annotated[
        UnitAccessService, Depends(Provide[Container.unit_access_service])
    ],
    nbs_id: Annotated[int, Query(gt=0)],
) -> ContingentResponse:
    user = security.get_user()
    # only NBS may change contingents; a Betreiberstandort has no NBS access
    nbs_access = nbs_access_service.get_access(user=user, nbs_id=nbs_id)
    betreiberstandort_ids = resource_access_service.get_readable_betreiberstandort_ids(
        user=user, nbs_id=nbs_access.nbs_id
    )

    nbs_contingent = nbs_contingent_repository.find(id=contingent.nbs_contingent_id)
    if (
        nbs_contingent is None
        or nbs_contingent.nbs_id != nbs_access.nbs_id
        or nbs_contingent.betreiberstandort_id not in betreiberstandort_ids
    ):
        raise HTTPException(status_code=404, detail="NBSContingent not found")

    unit_access = unit_access_service.get_access(user=user, nbs_id=nbs_id)
    if not unit_access.allows_contingent(
        org_unit_id=contingent.org_unit_id,
        research_unit_parent_id=_research_unit_parent_id(
            contingent.research_unit_id, research_unit_repository
        ),
    ):
        # same message as ContingentUnitValidator, so the units stay hidden
        raise ValidationError("Unit does not belong to this NBS")

    validation_service.validate(
        value=ContingentValidation(
            nbs_id=nbs_access.nbs_id,
            nbs_contingent_id=nbs_contingent.id,
            now=as_utc(clock()),
            org_unit_id=contingent.org_unit_id,
            research_unit_id=contingent.research_unit_id,
        )
    )
    saved = phase_service.assign(
        nbs_contingent=nbs_contingent,
        org_unit_id=contingent.org_unit_id,
        research_unit_id=contingent.research_unit_id,
        relative_share=contingent.relative_share,
        now=clock(),
    )
    return ContingentResponse.model_validate(
        {"contingent": _to_reads([saved], value_service)[0]}
    )


@router.delete("", status_code=204)
@inject
def delete_contingent(
    nbs_contingent_repository: Annotated[
        NBSContingentRepository, Depends(Provide[Container.nbs_contingent_repository])
    ],
    research_unit_repository: Annotated[
        ResearchUnitRepository, Depends(Provide[Container.research_unit_repository])
    ],
    validation_service: Annotated[
        ValidationService[ContingentValidation],
        Depends(Provide[Container.contingent_unit_validator]),
    ],
    phase_service: Annotated[
        ContingentPhaseService, Depends(Provide[Container.contingent_phase_service])
    ],
    clock: Annotated[Callable[[], datetime], Depends(Provide[Container.clock])],
    security: Annotated[Security, Depends(Provide[Container.security])],
    nbs_access_service: Annotated[
        NBSAccessService, Depends(Provide[Container.nbs_access_service])
    ],
    resource_access_service: Annotated[
        ResourceAccessService, Depends(Provide[Container.resource_access_service])
    ],
    unit_access_service: Annotated[
        UnitAccessService, Depends(Provide[Container.unit_access_service])
    ],
    nbs_id: Annotated[int, Query(gt=0)],
    nbs_contingent_id: Annotated[int, Query(gt=0)],
    org_unit_id: Annotated[int | None, Query(gt=0)] = None,
    research_unit_id: Annotated[int | None, Query(gt=0)] = None,
) -> Response:
    user = security.get_user()
    nbs_access = nbs_access_service.get_access(user=user, nbs_id=nbs_id)
    betreiberstandort_ids = resource_access_service.get_readable_betreiberstandort_ids(
        user=user, nbs_id=nbs_access.nbs_id
    )
    nbs_contingent = nbs_contingent_repository.find(id=nbs_contingent_id)
    if (
        nbs_contingent is None
        or nbs_contingent.nbs_id != nbs_access.nbs_id
        or nbs_contingent.betreiberstandort_id not in betreiberstandort_ids
    ):
        raise HTTPException(status_code=404, detail="NBSContingent not found")

    unit_access = unit_access_service.get_access(user=user, nbs_id=nbs_id)
    if not unit_access.allows_contingent(
        org_unit_id=org_unit_id,
        research_unit_parent_id=_research_unit_parent_id(
            research_unit_id, research_unit_repository
        ),
    ):
        # same message as ContingentUnitValidator, so the units stay hidden
        raise ValidationError("Unit does not belong to this NBS")

    now = as_utc(clock())
    validation_service.validate(
        value=ContingentValidation(
            nbs_id=nbs_access.nbs_id,
            nbs_contingent_id=nbs_contingent_id,
            now=now,
            org_unit_id=org_unit_id,
            research_unit_id=research_unit_id,
        )
    )
    phase_service.remove(
        nbs_contingent=nbs_contingent,
        org_unit_id=org_unit_id,
        research_unit_id=research_unit_id,
        now=now,
    )
    return Response(status_code=204)
