from collections.abc import Collection

from sqlmodel import Session, col, select

from moira.models import NBS
from moira.repositories import Repository


class NBSRepository(Repository[NBS]):
    def __init__(self, session: Session):
        super().__init__(session=session, model=NBS)

    def find_by(
        self,
        *,
        codes: Collection[str] | None = None,
    ) -> list[NBS]:
        statement = select(NBS)

        if codes is not None:
            statement = statement.where(col(NBS.id_for_cid).in_(codes)).order_by(
                NBS.name, NBS.id
            )

        return list(self.session.exec(statement).all())
