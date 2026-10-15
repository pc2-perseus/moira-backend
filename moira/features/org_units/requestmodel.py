from pydantic import BaseModel


class OrgUnitRequestModel(BaseModel):
    name: str
    short_code: str
    parent_id: int | None = None


class ResearchUnitRequestModel(BaseModel):
    name: str
    short_code: str
    parent_id: int | None = None
