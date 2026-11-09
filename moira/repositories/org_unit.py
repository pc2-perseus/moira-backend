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
        short_code: str | None = None,
    ) -> list[OrgUnit]:
        statement = select(OrgUnit)

        if nbs_id is not None:
            statement = statement.where(OrgUnit.nbs_id == nbs_id)
        if ids is not None:
            statement = statement.where(col(OrgUnit.id).in_(ids))
        if short_code is not None:
            statement = statement.where(OrgUnit.short_code == short_code)

        return list(self.session.exec(statement).all())

    def find_subtree_ids(
        self, *, nbs_id: int, authorized_group_ids: Collection[str]
    ) -> set[int]:
        """
        IDs of all OrgUnits of the NBS that carry one of the group IDs, plus all their
        descendants. Group IDs further down in a subtree are irrelevant.
        """
        # the NBS filter is essential: a group ID of one NBS must not open another
        # NBS. One query per level, to stay independent of the database dialect.
        roots = self.session.exec(
            select(OrgUnit.id).where(
                OrgUnit.nbs_id == nbs_id,
                col(OrgUnit.authorized_group_id).in_(authorized_group_ids),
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
