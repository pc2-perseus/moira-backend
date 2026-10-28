from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

from moira.models.link import NBSToBetreiberStandort, ResearchUnitToBetreiberStandort

if TYPE_CHECKING:
    from moira.models.nbs import NBS
    from moira.models.nbs_contingent import NBSContingent
    from moira.models.resource import Resource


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
    resources: list[Resource] = Relationship(back_populates="betreiberstandort")
    nbs_contingents: list[NBSContingent] = Relationship(
        back_populates="betreiberstandort"
    )
