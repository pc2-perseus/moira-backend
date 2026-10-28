from collections.abc import Collection

from sqlmodel import Session, col, select

from moira.models import NBSContingent
from moira.repositories import Repository


class NBSContingentRepository(Repository[NBSContingent]):
    def __init__(self, session: Session):
        super().__init__(session=session, model=NBSContingent)

    def find_by(
        self,
        *,
        betreiberstandort_ids: Collection[int] | None = None,
        nbs_id: int | None = None,
    ) -> list[NBSContingent]:
        statement = select(NBSContingent).order_by(
            col(NBSContingent.start_date), col(NBSContingent.id)
        )

        if betreiberstandort_ids is not None:
            statement = statement.where(
                col(NBSContingent.betreiberstandort_id).in_(betreiberstandort_ids)
            )
        if nbs_id is not None:
            statement = statement.where(NBSContingent.nbs_id == nbs_id)

        return list(self.session.exec(statement).all())
