from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

from moira.models.link import NBSToBetreiberStandort

if TYPE_CHECKING:
    from moira.models.betreiberstandort import BetreiberStandort
    from moira.models.nbs_contingent import NBSContingent
    from moira.models.org_unit import OrgUnit
    from moira.models.research_unit import ResearchUnit


class NBS(SQLModel, table=True):
    __tablename__ = "nbs"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    short_code: str
    id_for_cid: str = Field(unique=True, index=True)
    # Project part of a CID. Reserved for granting PIs/PCs of this project access to all units of this NB;
    authorised_project_id: str | None = Field(default=None)

    allowed_betreiberstandorte: list[BetreiberStandort] = Relationship(
        back_populates="allowed_nbs", link_model=NBSToBetreiberStandort
    )
    org_units: list[OrgUnit] = Relationship(back_populates="nbs")
    research_units: list[ResearchUnit] = Relationship(back_populates="nbs")
    nbs_contingents: list[NBSContingent] = Relationship(back_populates="nbs")
