from pydantic import BaseModel, ConfigDict, Field


class OrgUnitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    short_code: str
    nbs_id: int
    parent_id: int | None


class OrgUnitsResponse(BaseModel):
    org_units: list[OrgUnitRead] = Field(serialization_alias="org-units")


class OrgUnitResponse(BaseModel):
    org_unit: OrgUnitRead = Field(serialization_alias="org-unit")


class OrgUnitRequestModel(BaseModel):
    name: str
    short_code: str
    parent_id: int | None = None
