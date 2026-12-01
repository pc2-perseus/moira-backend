from collections.abc import Collection

from sqlmodel import Session, col, select

from moira.models import Resource
from moira.repositories import Repository


class ResourceRepository(Repository[Resource]):
    def __init__(self, session: Session):
        super().__init__(session=session, model=Resource)

    def find_by(
        self,
        *,
        betreiberstandort_ids: Collection[int] | None = None,
        short_code: str | None = None,
    ) -> list[Resource]:
        statement = select(Resource).order_by(Resource.name, col(Resource.id))

        if betreiberstandort_ids is not None:
            statement = statement.where(
                col(Resource.betreiberstandort_id).in_(betreiberstandort_ids)
            )
        if short_code is not None:
            statement = statement.where(Resource.short_code == short_code)

        return list(self.session.exec(statement).all())
