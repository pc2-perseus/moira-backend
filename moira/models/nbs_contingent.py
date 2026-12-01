from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKeyConstraint
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from moira.models.betreiberstandort import BetreiberStandort
    from moira.models.contingent import Contingent
    from moira.models.nbs import NBS
    from moira.models.resource import Resource


# This class represents the whole contingent for a NBS at a Betreiberstandort for the whole timeframe
# This contingent can then be used to assigned it to OrgUnits or ResearchUnits via Contingent
class NBSContingent(SQLModel, table=True):
    __tablename__ = "nbscontingent"
    __table_args__ = (
        CheckConstraint("value > 0", name="positive_value"),
        CheckConstraint("end_date > start_date", name="end_after_start"),
        # the NBS must be allowed to use the Betreiberstandort
        ForeignKeyConstraint(
            ["nbs_id", "betreiberstandort_id"],
            [
                "nbstobetreiberstandort.nbs_id",
                "nbstobetreiberstandort.betreiberstandort_id",
            ],
        ),
        # the resource must be offered by that Betreiberstandort
        ForeignKeyConstraint(
            ["resource_id", "betreiberstandort_id"],
            ["resource.id", "resource.betreiberstandort_id"],
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    nbs_id: int = Field(foreign_key="nbs.id", index=True)
    betreiberstandort_id: int = Field(foreign_key="betreiberstandort.id")
    # FK to resource is the composite one in __table_args__
    resource_id: int = Field(index=True)

    # absolute amount in the unit of the resource
    value: int
    start_date: datetime
    end_date: datetime

    nbs: NBS = Relationship(back_populates="nbs_contingents")
    betreiberstandort: BetreiberStandort = Relationship(
        back_populates="nbs_contingents"
    )
    resource: Resource = Relationship(
        back_populates="nbs_contingents",
        sa_relationship_kwargs={"overlaps": "betreiberstandort,nbs_contingents"},
    )
    contingents: list[Contingent] = Relationship(back_populates="nbs_contingent")
