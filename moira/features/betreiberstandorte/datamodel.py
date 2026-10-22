from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

from moira.internal.links import NBSToBetreiberStandort, ResearchUnitToBetreiberStandort

if TYPE_CHECKING:
    from moira.features.nbs.datamodel import NBS


class BetreiberStandort(SQLModel, table=True):
    __tablename__ = "betreiberstandort"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    short_code: str
    id_for_cid: str = Field(unique=True, index=True)

    allowed_nbs: list[NBS] = Relationship(
        back_populates="allowed_betreiberstandorte", link_model=NBSToBetreiberStandort
    )
    research_unit_links: list[ResearchUnitToBetreiberStandort] = Relationship(
        back_populates="betreiberstandort"
    )
