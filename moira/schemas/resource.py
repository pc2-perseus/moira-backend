from pydantic import BaseModel, ConfigDict, Field


class ResourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    unit: str
    unit_factor: int
    type: str


class ResourcesResponse(BaseModel):
    resources: list[ResourceRead] = Field(serialization_alias="resources")


class ResourceResponse(BaseModel):
    resource: ResourceRead = Field(serialization_alias="resource")
