from typing import Annotated

from fastapi import Depends
from sqlmodel import Session, col, select

from moira.features.nbs.datamodel import NBS
from moira.features.nbs.service import nbs_ids_for_betreiberstandort
from moira.features.org_units.datamodel import OrgUnit
from moira.features.org_units.responsemodel import OrgUnitRead
from moira.internal.database import get_database_session
from moira.internal.hierarchy import Hierarchy, build_hierarchy


class OrgUnitService:
    _database_session: Session

    def __init__(self, db_session: Session):
        self._database_session = db_session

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

    def _hierarchy(self, nbs_id: int) -> Hierarchy:
        site = self._database_session.get(NBS, nbs_id)
        assert site is not None
        return build_hierarchy(self._database_session, [site])

    def get_org_unit_trees(self, nbs_id: int) -> list[OrgUnitRead]:
        return self._hierarchy(nbs_id).nbs[0].org_units

    def get_org_unit_tree(self, org_unit: OrgUnit) -> OrgUnitRead:
        return self._hierarchy(org_unit.nbs_id).org_units[org_unit.id]

    def parent_creates_cycle(self, id: int, parent_id: int, nbs_id: int) -> bool:
        parents = {org.id: org.parent_id for org in self.get_org_units_for_nbs(nbs_id)}
        visited = {id}
        ancestor = parent_id
        while ancestor is not None:
            if ancestor in visited:
                return True
            visited.add(ancestor)
            ancestor = parents.get(ancestor)
        return False

    def create_org_unit(self, org_unit: OrgUnit) -> OrgUnit:
        self._database_session.add(org_unit)
        self._database_session.commit()
        self._database_session.refresh(org_unit)
        return org_unit

    def update_org_unit(self, org_unit: OrgUnit, data: dict) -> OrgUnit:
        org_unit.sqlmodel_update(data)
        self._database_session.add(org_unit)
        self._database_session.commit()
        self._database_session.refresh(org_unit)
        return org_unit

    def get_org_units_for_betreiberstandort(
        self, betreiberstandort_id: int
    ) -> list[OrgUnit]:
        org_units = self._database_session.exec(
            select(OrgUnit).where(
                col(OrgUnit.nbs_id).in_(
                    nbs_ids_for_betreiberstandort(betreiberstandort_id)
                )
            )
        )
        return org_units.all()


def generate_orgunit_service(
    db_session: Annotated[Session, Depends(get_database_session)],
) -> OrgUnitService:
    return OrgUnitService(db_session)
