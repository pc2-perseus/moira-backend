from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from moira.features.betreiberstandorte.datamodel import BetreiberStandort
    from moira.features.research_units.datamodel import ResearchUnit


class NBSToBetreiberStandort(SQLModel, table=True):
    __tablename__ = "nbstobetreiberstandort"

    nbs_id: int = Field(foreign_key="nbs.id", primary_key=True)
    betreiberstandort_id: int = Field(
        foreign_key="betreiberstandort.id", primary_key=True
    )


class ResearchUnitToBetreiberStandort(SQLModel, table=True):
    __tablename__ = "researchunittobetreiberstandort"

    research_unit_id: int = Field(foreign_key="researchunit.id", primary_key=True)
    betreiberstandort_id: int = Field(
        foreign_key="betreiberstandort.id", primary_key=True
    )
    cid: str

    research_unit: ResearchUnit = Relationship(back_populates="betreiberstandort_links")
    betreiberstandort: BetreiberStandort = Relationship(
        back_populates="research_unit_links"
    )
