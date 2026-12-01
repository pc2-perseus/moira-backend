from collections.abc import Collection

from sqlmodel import Session, col, select

from moira.models import BetreiberStandort, NBSToBetreiberStandort
from moira.repositories import Repository


class BetreiberStandortRepository(Repository[BetreiberStandort]):
    def __init__(self, session: Session):
        super().__init__(session=session, model=BetreiberStandort)

    def find_by(
        self,
        *,
        nbs_id: int | None = None,
        codes: Collection[str] | None = None,
    ) -> list[BetreiberStandort]:
        statement = select(BetreiberStandort)

        if nbs_id is not None:
            statement = statement.join(
                NBSToBetreiberStandort,
                col(BetreiberStandort.id)
                == NBSToBetreiberStandort.betreiberstandort_id,
            ).where(NBSToBetreiberStandort.nbs_id == nbs_id)

        if codes is not None:
            statement = statement.where(col(BetreiberStandort.id_for_cid).in_(codes))

        return list(self.session.exec(statement).all())
