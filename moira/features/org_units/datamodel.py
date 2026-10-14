from sqlmodel import Field, Relationship, SQLModel


### Relationship models
class NBSToBetreiberStandort(SQLModel, table=True):
    nbs_id: int = Field(foreign_key="nbs.id", primary_key=True)
    betreiberstandort_id: int = Field(
        foreign_key="betreiberstandort.id", primary_key=True
    )
    # maybe add contingents later


class ResearchUnitToBetreiberStandort(SQLModel, table=True):
    research_unit_id: int = Field(foreign_key="researchunit.id", primary_key=True)
    betreiberstandort_id: int = Field(
        foreign_key="betreiberstandort.id", primary_key=True
    )
    cid: str

    research_unit: ResearchUnit = Relationship(back_populates="betreiberstandort_links")
    betreiberstandort: BetreiberStandort = Relationship(
        back_populates="research_unit_links"
    )


### Org units
# Tier-3 Anbieter
class BetreiberStandort(SQLModel, table=True):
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


# NBS = Nutzungsberechtiger Standort, Tier-3 Kunden
class NBS(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    short_code: str
    id_for_cid: str = Field(unique=True, index=True)

    allowed_betreiberstandorte: list[BetreiberStandort] = Relationship(
        back_populates="allowed_nbs", link_model=NBSToBetreiberStandort
    )
    org_units: list[OrgUnit] = Relationship(back_populates="nbs")
    research_units: list[ResearchUnit] = Relationship(back_populates="nbs")


class OrgUnit(SQLModel, table=True):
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


class ResearchUnit(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    short_code: str
    nbs_id: int = Field(foreign_key="nbs.id")
    nbs: NBS = Relationship(back_populates="research_units")
    parent_id: int | None = Field(default=None, foreign_key="orgunit.id")
    parent: OrgUnit | None = Relationship(back_populates="research_units")
    betreiberstandort_links: list[ResearchUnitToBetreiberStandort] = Relationship(
        back_populates="research_unit"
    )
