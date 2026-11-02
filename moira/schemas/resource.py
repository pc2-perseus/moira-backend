from pydantic import BaseModel, ConfigDict, Field

from moira.models.resource import ResourceType


class ResourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    betreiberstandort_id: int
    name: str
    short_code: str
    unit: str
    unit_factor: int
    type: ResourceType


class ResourcesResponse(BaseModel):
    resources: list[ResourceRead] = Field(serialization_alias="resources")


class ResourceResponse(BaseModel):
    resource: ResourceRead = Field(serialization_alias="resource")


class ResourceRequestModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255)
    short_code: str = Field(min_length=1, max_length=64)
    unit: str = Field(min_length=1, max_length=64)
    unit_factor: int = Field(gt=0)
    type: ResourceType
