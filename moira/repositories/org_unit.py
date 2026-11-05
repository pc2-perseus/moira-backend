from collections.abc import Collection

from sqlmodel import Session, col, select

from moira.models import OrgUnit
from moira.repositories import Repository


class OrgUnitRepository(Repository[OrgUnit]):
    def __init__(self, session: Session):
        super().__init__(session=session, model=OrgUnit)

    def find_by(
        self,
        *,
        nbs_id: int | None = None,
        ids: Collection[int] | None = None,
    ) -> list[OrgUnit]:
        statement = select(OrgUnit)

        if nbs_id is not None:
            statement = statement.where(OrgUnit.nbs_id == nbs_id)
        if ids is not None:
            statement = statement.where(col(OrgUnit.id).in_(ids))

        return list(self.session.exec(statement).all())

    def find_subtree_ids(
        self, *, nbs_id: int, authorised_project_ids: Collection[str]
    ) -> set[int]:
        """
        IDs of all OrgUnits of the NBS that carry one of the project IDs, plus all their
        descendants. Project IDs further down in a subtree are irrelevant.
        """
        # the NBS filter is essential: a project ID of one NBS must not open another
        # NBS. One query per level, to stay independent of the database dialect.
        roots = self.session.exec(
            select(OrgUnit.id).where(
                OrgUnit.nbs_id == nbs_id,
                col(OrgUnit.authorised_project_id).in_(authorised_project_ids),
            )
        ).all()
        found: set[int] = {id for id in roots if id is not None}
        level = set(found)
        while level:
            children = self.session.exec(
                select(OrgUnit.id).where(
                    OrgUnit.nbs_id == nbs_id, col(OrgUnit.parent_id).in_(level)
                )
            ).all()
            level = {id for id in children if id is not None} - found
            found |= level
        return found
