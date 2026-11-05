from fastapi import APIRouter

from moira.api.endpoints import (
    betreiberstandort,
    contingent,
    nbs,
    nbs_contingent,
    org_unit,
    research_unit,
    research_unit_cid,
    resource,
    security,
)

router = APIRouter()
router.include_router(security.router)

router.include_router(nbs.router)
router.include_router(betreiberstandort.router)
router.include_router(org_unit.router)
router.include_router(research_unit.router)
router.include_router(research_unit_cid.router)
router.include_router(resource.router)
router.include_router(nbs_contingent.router)
router.include_router(contingent.router)
