from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

from moira.features.org_units.datamodel import OrgUnit
from moira.internal.links import ResearchUnitToBetreiberStandort

if TYPE_CHECKING:
    from moira.features.nbs.datamodel import NBS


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
