from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from moira.models.nbs_contingent import NBSContingent
    from moira.models.org_unit import OrgUnit
    from moira.models.research_unit import ResearchUnit


# A Contingent assigns part of a NBSContingent to an OrgUnit or a ResearchUnit for a timeframe.
#
# The share is NOT a percentage. NBS administrators assign a whole-number weight from
# 1 to 100 000, and the actual fraction is derived from the weights of all siblings:
#
#     fraction = relative_share / sum(relative_share of all siblings, including itself)
#
# Siblings are the Contingents of the same NBSContingent whose units have the same parent
# and whose timeframes overlap. Root OrgUnits and ResearchUnits (no parent) are siblings.
# An absent contingent means no allocation for that phase. A unit below an ancestor
# without a contingent also receives nothing.
#
# Examples (siblings -> resulting fraction of their parent):
#     one unit with share 1             -> 100%
#     two units with shares 1 and 1     -> 50% and 50%
#     two units with shares 2 and 1     -> 66.6% and 33.3%
#
# The fractions are applied down the tree. The absolute amount of a unit is therefore:
#
#     NBSContingent.value * fraction(root OrgUnit) * ... * fraction(unit)
#
# Example: NBSContingent.value = 1000, OrgUnit A (share 1) and OrgUnit B (share 1),
# ResearchUnit R below A with share 3 and ResearchUnit S below A with share 1:
#     A = 500, B = 500, R = 500 * 3/4 = 375, S = 500 * 1/4 = 125
#
# The timeframe of a Contingent must lie within the one of its NBSContingent. This is not
# enforced by the database but has to be checked in the application.
class Contingent(SQLModel, table=True):
    __tablename__ = "contingent"
    __table_args__ = (
        CheckConstraint(
            "(org_unit_id IS NULL) <> (research_unit_id IS NULL)",
            name="one_associated_unit",
        ),
        CheckConstraint("relative_share >= 1", name="positive_relative_share"),
        CheckConstraint("end_date > start_date", name="end_after_start"),
    )

    id: int | None = Field(default=None, primary_key=True)

    nbs_contingent_id: int = Field(foreign_key="nbscontingent.id", index=True)
    org_unit_id: int | None = Field(default=None, foreign_key="orgunit.id")
    research_unit_id: int | None = Field(default=None, foreign_key="researchunit.id")
    start_date: datetime
    end_date: datetime
    # weight among the siblings, see the description above
    relative_share: int

    nbs_contingent: NBSContingent = Relationship(back_populates="contingents")
    org_unit: OrgUnit = Relationship(back_populates="contingents")
    research_unit: ResearchUnit = Relationship(back_populates="contingents")

    @property
    def associated_unit(self) -> OrgUnit | ResearchUnit | None:
        return self.org_unit or self.research_unit

    @property
    def associated_unit_id(self) -> int | None:
        return self.org_unit_id or self.research_unit_id

    @property
    def associated_unit_type(self) -> str:
        return "org_unit" if self.org_unit_id is not None else "research_unit"
