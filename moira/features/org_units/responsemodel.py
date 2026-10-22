from pydantic import BaseModel, ConfigDict, Field

from moira.features.research_units.responsemodel import ResearchUnitRead


class OrgUnitRead(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: int
    name: str
    short_code: str
    nbs_id: int
    org_units: list[OrgUnitRead] = Field(default_factory=list)
    research_units: list[ResearchUnitRead] = Field(default_factory=list)


class OrgUnitsResponse(BaseModel):
    org_units: list[OrgUnitRead] = Field(serialization_alias="org-units")


class OrgUnitResponse(BaseModel):
    org_unit: OrgUnitRead = Field(serialization_alias="org-unit")
