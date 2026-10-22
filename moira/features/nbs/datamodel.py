from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

from moira.internal.links import NBSToBetreiberStandort

if TYPE_CHECKING:
    from moira.features.betreiberstandorte.datamodel import BetreiberStandort
    from moira.features.org_units.datamodel import OrgUnit
    from moira.features.research_units.datamodel import ResearchUnit


class NBS(SQLModel, table=True):
    __tablename__ = "nbs"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    short_code: str
    id_for_cid: str = Field(unique=True, index=True)

    allowed_betreiberstandorte: list[BetreiberStandort] = Relationship(
        back_populates="allowed_nbs", link_model=NBSToBetreiberStandort
    )
    org_units: list[OrgUnit] = Relationship(back_populates="nbs")
    research_units: list[ResearchUnit] = Relationship(back_populates="nbs")
