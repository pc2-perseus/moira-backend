from pydantic import BaseModel, ConfigDict


class NBSRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    short_code: str
    id_for_cid: str
    authorised_project_id: str | None


class NBSListResponse(BaseModel):
    nbs: list[NBSRead]
