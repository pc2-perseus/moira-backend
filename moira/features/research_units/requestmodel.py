from pydantic import BaseModel


class ResearchUnitRequestModel(BaseModel):
    name: str
    short_code: str
    parent_id: int
