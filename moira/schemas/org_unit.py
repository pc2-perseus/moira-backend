from pydantic import BaseModel, ConfigDict, Field

from moira.schemas.group_id import GroupId
from moira.schemas.short_code import UnitShortCode


class OrgUnitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    short_code: str
    authorized_group_id: str | None
    nbs_id: int
    parent_id: int | None


class OrgUnitsResponse(BaseModel):
    org_units: list[OrgUnitRead] = Field(serialization_alias="org-units")


class OrgUnitResponse(BaseModel):
    org_unit: OrgUnitRead = Field(serialization_alias="org-unit")


class OrgUnitUpdateModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    authorized_group_id: GroupId | None = None
    parent_id: int | None = Field(default=None, gt=0)


class OrgUnitRequestModel(OrgUnitUpdateModel):
    # set once on creation, immutable afterwards
    short_code: UnitShortCode
