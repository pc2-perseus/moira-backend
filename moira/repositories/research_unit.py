from collections.abc import Collection

from sqlmodel import Session, col, select

from moira.models import ResearchUnit
from moira.repositories import Repository


class ResearchUnitRepository(Repository[ResearchUnit]):
    def __init__(self, session: Session):
        super().__init__(session=session, model=ResearchUnit)

    def find_by(
        self,
        *,
        nbs_id: int | None = None,
        parent_id: int | None = None,
        parent_ids: Collection[int] | None = None,
        short_code: str | None = None,
    ) -> list[ResearchUnit]:
        statement = select(ResearchUnit)
        if nbs_id is not None:
            statement = statement.where(ResearchUnit.nbs_id == nbs_id)
        if parent_id is not None:
            statement = statement.where(ResearchUnit.parent_id == parent_id)
        if parent_ids is not None:
            statement = statement.where(col(ResearchUnit.parent_id).in_(parent_ids))
        if short_code is not None:
            statement = statement.where(ResearchUnit.short_code == short_code)
        return list(self.session.exec(statement).all())
