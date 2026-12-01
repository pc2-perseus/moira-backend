from typing import TYPE_CHECKING

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel

from moira.models.link import ResearchUnitToBetreiberStandort
from moira.models.org_unit import OrgUnit

if TYPE_CHECKING:
    from moira.models.contingent import Contingent
    from moira.models.nbs import NBS


class ResearchUnit(SQLModel, table=True):
    __tablename__ = "researchunit"

    # short_code is unique within an NBS across OrgUnits and ResearchUnits (the
    # cross-table part is enforced by triggers) and immutable (also by trigger)
    __table_args__ = (UniqueConstraint("nbs_id", "short_code"),)

    id: int | None = Field(default=None, primary_key=True)
    name: str
    short_code: str
    nbs_id: int = Field(foreign_key="nbs.id")
    nbs: NBS = Relationship(back_populates="research_units")
    parent_id: int | None = Field(default=None, foreign_key="orgunit.id")
    parent: OrgUnit | None = Relationship(back_populates="research_units")
    betreiberstandort_links: list[ResearchUnitToBetreiberStandort] = Relationship(
        back_populates="research_unit",
        sa_relationship_kwargs={"cascade": "all, delete"},
    )
    contingents: list[Contingent] = Relationship(
        back_populates="research_unit",
        sa_relationship_kwargs={"cascade": "all, delete"},
    )
