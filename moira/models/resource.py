from enum import Enum
from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from moira.models.betreiberstandort import BetreiberStandort


class ResourceType(Enum):
    CUMULATIVE = "cumulative"
    SNAPSHOT = "snapshot"


class Resource(SQLModel, table=True):
    __tablename__ = "resource"

    id: int | None = Field(default=None, primary_key=True)
    betreiberstandort: BetreiberStandort = Relationship(back_populates="resources")
    betreiberstandort_id: int | None = Field(
        default=None, foreign_key="betreiberstandort.id"
    )

    name: str
    shortcode: str
    unit: str
    unit_factor: int
    type: ResourceType
