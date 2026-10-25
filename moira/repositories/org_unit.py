from sqlmodel import Session, select

from moira.models import OrgUnit
from moira.repositories import Repository


class OrgUnitRepository(Repository[OrgUnit]):
    def __init__(self, session: Session):
        super().__init__(session=session, model=OrgUnit)

    def find_by(
        self,
        *,
        nbs_id: int | None = None,
    ) -> list[OrgUnit]:
        statement = select(OrgUnit)

        if nbs_id is not None:
            statement = statement.where(OrgUnit.nbs_id == nbs_id)

        return list(self.session.exec(statement).all())
