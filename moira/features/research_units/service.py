from typing import Annotated

from fastapi import Depends
from sqlmodel import Session, col, select

from moira.features.nbs.service import nbs_ids_for_betreiberstandort
from moira.features.research_units.datamodel import ResearchUnit
from moira.internal.database import get_database_session


class ResearchUnitService:
    _database_session: Session

    def __init__(self, db_session: Session):
        self._database_session = db_session

    def get_research_units_for_org_unit(
        self, org_unit_id: int, nbs_id: int
    ) -> list[ResearchUnit]:
        research_units = self._database_session.exec(
            select(ResearchUnit).where(
                ResearchUnit.parent_id == org_unit_id, ResearchUnit.nbs_id == nbs_id
            )
        )
        return research_units.all()

    def get_research_units_for_nbs(self, nbs_id: int) -> list[ResearchUnit]:
        research_units = self._database_session.exec(
            select(ResearchUnit).where(ResearchUnit.nbs_id == nbs_id)
        )
        return research_units.all()

    def create_research_unit(self, research_unit: ResearchUnit) -> ResearchUnit:
        self._database_session.add(research_unit)
        self._database_session.commit()
        self._database_session.refresh(research_unit)
        return research_unit

    def get_research_unit(self, id: int, nbs_id: int) -> ResearchUnit | None:
        research_unit = self._database_session.exec(
            select(ResearchUnit).where(
                ResearchUnit.id == id, ResearchUnit.nbs_id == nbs_id
            )
        )
        return research_unit.first()

    def update_research_unit(
        self, research_unit: ResearchUnit, data: dict
    ) -> ResearchUnit:
        research_unit.sqlmodel_update(data)
        self._database_session.add(research_unit)
        self._database_session.commit()
        self._database_session.refresh(research_unit)
        return research_unit

    def get_research_units_for_betreiberstandort(
        self, betreiberstandort_id: int
    ) -> list[ResearchUnit]:
        research_units = self._database_session.exec(
            select(ResearchUnit).where(
                col(ResearchUnit.nbs_id).in_(
                    nbs_ids_for_betreiberstandort(betreiberstandort_id)
                )
            )
        )
        return research_units.all()


def generate_researchunit_service(
    db_session: Annotated[Session, Depends(get_database_session)],
) -> ResearchUnitService:
    return ResearchUnitService(db_session)
