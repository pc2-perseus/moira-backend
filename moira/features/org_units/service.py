from sqlmodel import Session, col, select

from moira.features.org_units.datamodel import BetreiberStandort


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
