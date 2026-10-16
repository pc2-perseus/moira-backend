from sqlmodel import Session, col, select

from moira.features.org_units.datamodel import (
    NBS,
    BetreiberStandort,
    NBSToBetreiberStandort,
    OrgUnit,
    ResearchUnit,
)


class OrgUnitService:
    _database_session: Session

    def __init__(self, db_session: Session):
        self._database_session = db_session

    def get_betreiberstandort(self, id: int) -> BetreiberStandort | None:
        betreiber_standort = self._database_session.exec(
            select(BetreiberStandort).where(BetreiberStandort.id == id)
        )
        return betreiber_standort.first()

    def get_betreiberstandorte(self, ids: list[int]) -> list[BetreiberStandort]:
        betreiber_standorte = self._database_session.exec(
            select(BetreiberStandort).where(col(BetreiberStandort.id).in_(ids))
        )
        return betreiber_standorte.all()

    def get_nbs(self, id: int) -> NBS | None:
        nbs = self._database_session.exec(select(NBS).where(NBS.id == id))
        return nbs.first()

    def get_org_units_for_nbs(self, nbs_id: int) -> list[OrgUnit]:
        org_units = self._database_session.exec(
            select(OrgUnit).where(OrgUnit.nbs_id == nbs_id)
        )
        return org_units.all()

    def get_org_unit(self, id: int, nbs_id: int) -> OrgUnit | None:
        org_unit = self._database_session.exec(
            select(OrgUnit).where(OrgUnit.id == id, OrgUnit.nbs_id == nbs_id)
        )
        return org_unit.first()

    def get_research_units_for_org_unit(self, org_unit_id: int) -> list[ResearchUnit]:
        research_units = self._database_session.exec(
            select(ResearchUnit).where(ResearchUnit.parent_id == org_unit_id)
        )
        return research_units.all()

    def create_org_unit(self, org_unit: OrgUnit) -> OrgUnit:
        self._database_session.add(org_unit)
        self._database_session.commit()
        return org_unit

    def create_research_unit(self, research_unit: ResearchUnit) -> ResearchUnit:
        self._database_session.add(research_unit)
        self._database_session.commit()
        return research_unit

    def get_research_unit(self, id: int, nbs_id: int) -> ResearchUnit | None:
        research_unit = self._database_session.exec(
            select(ResearchUnit).where(
                ResearchUnit.id == id, ResearchUnit.nbs_id == nbs_id
            )
        )
        return research_unit.first()

    def update_org_unit(self, org_unit: OrgUnit, data: dict) -> OrgUnit:
        org_unit.sqlmodel_update(data)
        self._database_session.add(org_unit)
        self._database_session.commit()
        self._database_session.refresh(org_unit)
        return org_unit

    def update_research_unit(
        self, research_unit: ResearchUnit, data: dict
    ) -> ResearchUnit:
        research_unit.sqlmodel_update(data)
        self._database_session.add(research_unit)
        self._database_session.commit()
        self._database_session.refresh(research_unit)
        return research_unit

    def _nbs_ids_for_betreiberstandort(self, betreiberstandort_id: int):
        # NBS which have a relation to the Betreiberstandort
        return select(NBSToBetreiberStandort.nbs_id).where(
            NBSToBetreiberStandort.betreiberstandort_id == betreiberstandort_id
        )

    def get_nbs_for_betreiberstandort(self, betreiberstandort_id: int) -> list[NBS]:
        nbs = self._database_session.exec(
            select(NBS).where(
                col(NBS.id).in_(
                    self._nbs_ids_for_betreiberstandort(betreiberstandort_id)
                )
            )
        )
        return nbs.all()

    def get_nbs_by_id_for_betreiberstandort(
        self, id: int, betreiberstandort_id: int
    ) -> NBS | None:
        nbs = self._database_session.exec(
            select(NBS).where(
                NBS.id == id,
                col(NBS.id).in_(
                    self._nbs_ids_for_betreiberstandort(betreiberstandort_id)
                ),
            )
        )
        return nbs.first()

    def get_org_units_for_betreiberstandort(
        self, betreiberstandort_id: int
    ) -> list[OrgUnit]:
        org_units = self._database_session.exec(
            select(OrgUnit).where(
                col(OrgUnit.nbs_id).in_(
                    self._nbs_ids_for_betreiberstandort(betreiberstandort_id)
                )
            )
        )
        return org_units.all()

    def get_research_units_for_betreiberstandort(
        self, betreiberstandort_id: int
    ) -> list[ResearchUnit]:
        research_units = self._database_session.exec(
            select(ResearchUnit).where(
                col(ResearchUnit.nbs_id).in_(
                    self._nbs_ids_for_betreiberstandort(betreiberstandort_id)
                )
            )
        )
        return research_units.all()
