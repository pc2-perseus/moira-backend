from collections.abc import Collection, Iterable
from datetime import datetime

from sqlmodel import Session, col, or_, select

from moira.models import Contingent, NBSContingent, OrgUnit, ResearchUnit
from moira.repositories import Repository


class ContingentRepository(Repository[Contingent]):
    def __init__(self, session: Session):
        super().__init__(session=session, model=Contingent)

    def find_by(
        self,
        *,
        betreiberstandort_ids: Collection[int] | None = None,
        nbs_id: int | None = None,
        nbs_contingent_id: int | None = None,
        org_unit_id: int | None = None,
        research_unit_id: int | None = None,
        within_org_unit_ids: Collection[int] | None = None,
    ) -> list[Contingent]:
        statement = (
            select(Contingent)
            .join(NBSContingent, col(Contingent.nbs_contingent_id) == NBSContingent.id)
            .order_by(col(Contingent.start_date), col(Contingent.id))
        )

        if betreiberstandort_ids is not None:
            statement = statement.where(
                col(NBSContingent.betreiberstandort_id).in_(betreiberstandort_ids)
            )
        if nbs_id is not None:
            statement = statement.where(NBSContingent.nbs_id == nbs_id)
        if nbs_contingent_id is not None:
            statement = statement.where(
                Contingent.nbs_contingent_id == nbs_contingent_id
            )
        if org_unit_id is not None:
            statement = statement.where(Contingent.org_unit_id == org_unit_id)
        if research_unit_id is not None:
            statement = statement.where(Contingent.research_unit_id == research_unit_id)

        if within_org_unit_ids is not None:
            # OrgUnits of the subtrees and ResearchUnits directly below them
            statement = statement.where(
                or_(
                    col(Contingent.org_unit_id).in_(within_org_unit_ids),
                    col(Contingent.research_unit_id).in_(
                        select(ResearchUnit.id).where(
                            col(ResearchUnit.parent_id).in_(within_org_unit_ids)
                        )
                    ),
                )
            )

        return list(self.session.exec(statement).all())

    def find_active(self, *, nbs_contingent_id: int, at: datetime) -> list[Contingent]:
        """Contingents of a NBSContingent whose timeframe contains `at` (end exclusive)."""
        statement = select(Contingent).where(
            Contingent.nbs_contingent_id == nbs_contingent_id,
            Contingent.start_date <= at,
            Contingent.end_date > at,
        )
        return list(self.session.exec(statement).all())

    def save_all(
        self, entities: Iterable[Contingent], *, deleted: Iterable[Contingent] = ()
    ) -> list[Contingent]:
        """Save and delete contingents in a single transaction."""
        saved = list(entities)
        try:
            for entity in deleted:
                self.session.delete(entity)
            self.session.add_all(saved)
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        for entity in saved:
            self.session.refresh(entity)
        return saved

    def unit_parent_id(
        self, *, org_unit_id: int | None, research_unit_id: int | None
    ) -> int | None:
        """The parent OrgUnit of a unit, None for a root OrgUnit."""
        if org_unit_id is not None:
            org_unit = self.session.get(OrgUnit, org_unit_id)
            return org_unit.parent_id if org_unit is not None else None
        if research_unit_id is not None:
            research_unit = self.session.get(ResearchUnit, research_unit_id)
            return research_unit.parent_id if research_unit is not None else None
        return None
