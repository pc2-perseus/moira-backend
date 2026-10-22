from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from moira.features.nbs.datamodel import NBS
    from moira.features.research_units.datamodel import ResearchUnit


class OrgUnit(SQLModel, table=True):
    __tablename__ = "orgunit"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    short_code: str
    nbs_id: int = Field(foreign_key="nbs.id")
    nbs: NBS = Relationship(back_populates="org_units")
    parent_id: int | None = Field(default=None, foreign_key="orgunit.id")
    parent: OrgUnit = Relationship(
        back_populates="children",
        sa_relationship_kwargs={"remote_side": "OrgUnit.id"},
    )
    children: list[OrgUnit] = Relationship(back_populates="parent")
    research_units: list[ResearchUnit] = Relationship(back_populates="parent")
