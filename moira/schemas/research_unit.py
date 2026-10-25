from pydantic import BaseModel, ConfigDict, Field


class ResearchUnitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    short_code: str
    nbs_id: int
    parent_id: int


class ResearchUnitsResponse(BaseModel):
    research_units: list[ResearchUnitRead] = Field(serialization_alias="research-units")


class ResearchUnitResponse(BaseModel):
    research_unit: ResearchUnitRead = Field(serialization_alias="research-unit")


class ResearchUnitRequestModel(BaseModel):
    name: str
    short_code: str
    parent_id: int
