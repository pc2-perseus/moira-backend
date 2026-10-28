from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from moira.models.betreiberstandort import BetreiberStandort
    from moira.models.nbs_contingent import NBSContingent


class ResourceType(str, Enum):
    CUMULATIVE = "cumulative"
    SNAPSHOT = "snapshot"


# A resource offered by the cluster of exactly one Betreiberstandort (e.g. CPU core hours, storage)
class Resource(SQLModel, table=True):
    __tablename__ = "resource"
    __table_args__ = (
        UniqueConstraint("betreiberstandort_id", "short_code"),
        # target for the composite FK of NBSContingent, which guarantees that
        # the resource belongs to the Betreiberstandort of the contingent
        UniqueConstraint("id", "betreiberstandort_id"),
    )

    id: int | None = Field(default=None, primary_key=True)
    betreiberstandort_id: int = Field(foreign_key="betreiberstandort.id", index=True)

    name: str
    short_code: str
    # display only: contingent values are stored in the base unit (e.g. 1000000 core hours),
    # the frontend shows value / unit_factor followed by the unit (e.g. 1 "Millionen")
    unit: str
    unit_factor: int
    type: ResourceType

    betreiberstandort: BetreiberStandort = Relationship(back_populates="resources")
    nbs_contingents: list[NBSContingent] = Relationship(
        back_populates="resource",
        sa_relationship_kwargs={"overlaps": "betreiberstandort,nbs_contingents"},
    )
