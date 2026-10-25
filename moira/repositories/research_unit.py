from sqlmodel import Session, select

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
    ) -> list[ResearchUnit]:
        statement = select(ResearchUnit)
        if nbs_id is not None:
            statement = statement.where(ResearchUnit.nbs_id == nbs_id)
        if parent_id is not None:
            statement = statement.where(ResearchUnit.parent_id == parent_id)
        return list(self.session.exec(statement).all())
