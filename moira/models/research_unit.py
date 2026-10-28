from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

from moira.models.link import ResearchUnitToBetreiberStandort
from moira.models.org_unit import OrgUnit

if TYPE_CHECKING:
    from moira.models.contingent import Contingent
    from moira.models.nbs import NBS


class ResearchUnit(SQLModel, table=True):
    __tablename__ = "researchunit"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    short_code: str
    nbs_id: int = Field(foreign_key="nbs.id")
    nbs: NBS = Relationship(back_populates="research_units")
    parent_id: int = Field(foreign_key="orgunit.id")
    parent: OrgUnit = Relationship(back_populates="research_units")
    betreiberstandort_links: list[ResearchUnitToBetreiberStandort] = Relationship(
        back_populates="research_unit"
    )
    contingents: list[Contingent] = Relationship(back_populates="research_unit")
