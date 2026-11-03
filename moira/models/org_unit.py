from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from moira.models.contingent import Contingent
    from moira.models.nbs import NBS
    from moira.models.research_unit import ResearchUnit


class OrgUnit(SQLModel, table=True):
    __tablename__ = "orgunit"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    short_code: str
    # Project part of a CID. Reserved for granting PIs/PCs of this project access to this OrgUnit and its descendants
    authorised_project_id: str | None = Field(default=None)
    nbs_id: int = Field(foreign_key="nbs.id")
    nbs: NBS = Relationship(back_populates="org_units")
    parent_id: int | None = Field(default=None, foreign_key="orgunit.id")
    parent: OrgUnit = Relationship(
        back_populates="children",
        sa_relationship_kwargs={"remote_side": "OrgUnit.id"},
    )
    children: list[OrgUnit] = Relationship(
        back_populates="parent", sa_relationship_kwargs={"cascade": "all, delete"}
    )
    research_units: list[ResearchUnit] = Relationship(
        back_populates="parent", sa_relationship_kwargs={"cascade": "all, delete"}
    )
    contingents: list[Contingent] = Relationship(
        back_populates="org_unit", sa_relationship_kwargs={"cascade": "all, delete"}
    )
