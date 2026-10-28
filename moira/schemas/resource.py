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
    name: str
    short_code: str
    unit: str
    unit_factor: int = Field(gt=0)
    type: ResourceType
