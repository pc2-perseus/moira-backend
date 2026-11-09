from pydantic import BaseModel, ConfigDict, Field

from moira.schemas.short_code import UnitShortCode


class ResearchUnitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    short_code: str
    nbs_id: int
    parent_id: int | None


class ResearchUnitsResponse(BaseModel):
    research_units: list[ResearchUnitRead] = Field(serialization_alias="research-units")


class ResearchUnitResponse(BaseModel):
    research_unit: ResearchUnitRead = Field(serialization_alias="research-unit")


class ResearchUnitRequestModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255)
    short_code: UnitShortCode
    parent_id: int | None = Field(default=None, gt=0)


class ResearchUnitCIDRequestModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    cid: str | None = Field(pattern=r"^[0-9]{6}$")


class ResearchUnitCIDResponse(BaseModel):
    cid: str | None
