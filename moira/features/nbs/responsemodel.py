from pydantic import BaseModel, ConfigDict, Field

from moira.features.betreiberstandorte.datamodel import BetreiberStandort
from moira.features.org_units.responsemodel import OrgUnitRead


class NBSRead(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: int
    name: str
    short_code: str
    id_for_cid: str
    org_units: list[OrgUnitRead] = Field(default_factory=list)
    betreiberstandorte: list[BetreiberStandort] = Field(default_factory=list)


class NBSResponse(BaseModel):
    nbs: NBSRead


class NBSListResponse(BaseModel):
    nbs: list[NBSRead]
