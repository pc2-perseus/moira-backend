from fastapi import APIRouter

from moira.api.endpoints import (
    betreiberstandort,
    nbs,
    org_unit,
    research_unit,
    resource,
    security,
)

router = APIRouter()
router.include_router(security.router)

router.include_router(nbs.router)
router.include_router(betreiberstandort.router)
router.include_router(org_unit.router)
router.include_router(research_unit.router)
router.include_router(resource.router)
