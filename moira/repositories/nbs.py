from collections.abc import Collection

from sqlmodel import Session, col, select

from moira.models import NBS, BetreiberStandort, NBSToBetreiberStandort
from moira.repositories import Repository


class NBSRepository(Repository[NBS]):
    def __init__(self, session: Session):
        super().__init__(session=session, model=NBS)

    def find_by(
        self,
        *,
        codes: Collection[str] | None = None,
        betreiberstandort_code: str | None = None,
    ) -> list[NBS]:
        statement = select(NBS)

        if betreiberstandort_code is not None:
            statement = (
                statement.join(
                    NBSToBetreiberStandort,
                    col(NBS.id) == NBSToBetreiberStandort.nbs_id,
                )
                .join(
                    BetreiberStandort,
                    col(BetreiberStandort.id)
                    == NBSToBetreiberStandort.betreiberstandort_id,
                )
                .where(BetreiberStandort.id_for_cid == betreiberstandort_code)
                .order_by(NBS.name, NBS.id)
            )

        if codes is not None:
            statement = statement.where(col(NBS.id_for_cid).in_(codes)).order_by(
                NBS.name, NBS.id
            )

        return list(self.session.exec(statement).all())
