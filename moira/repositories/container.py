from dependency_injector.containers import DeclarativeContainer
from dependency_injector.providers import (
    Dependency,
    Factory,
    Provider,
)
from sqlmodel import Session

from moira.repositories.betreiberstandort import BetreiberStandortRepository
from moira.repositories.contingent import ContingentRepository
from moira.repositories.nbs import NBSRepository
from moira.repositories.nbs_contingent import NBSContingentRepository
from moira.repositories.org_unit import OrgUnitRepository
from moira.repositories.research_unit import ResearchUnitRepository
from moira.repositories.research_unit_to_betreiberstandort import (
    ResearchUnitToBetreiberStandortRepository,
)
from moira.repositories.resource import ResourceRepository


class Container(DeclarativeContainer):
    session: Dependency[Session] = Dependency()

    nbs: Provider[NBSRepository] = Factory(NBSRepository, session=session)
    betreiberstandort: Provider[BetreiberStandortRepository] = Factory(
        BetreiberStandortRepository, session=session
    )
    org_unit: Provider[OrgUnitRepository] = Factory(OrgUnitRepository, session=session)
    research_unit: Provider[ResearchUnitRepository] = Factory(
        ResearchUnitRepository, session=session
    )
    research_unit_to_betreiberstandort: Provider[
        ResearchUnitToBetreiberStandortRepository
    ] = Factory(ResearchUnitToBetreiberStandortRepository, session=session)
    resource: Provider[ResourceRepository] = Factory(
        ResourceRepository, session=session
    )
    nbs_contingent: Provider[NBSContingentRepository] = Factory(
        NBSContingentRepository, session=session
    )
    contingent: Provider[ContingentRepository] = Factory(
        ContingentRepository, session=session
    )
