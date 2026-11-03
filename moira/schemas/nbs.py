from pydantic import BaseModel, ConfigDict

from moira.schemas.project_id import ProjectId


class NBSRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    short_code: str
    id_for_cid: str
    authorised_project_id: str | None


class NBSListResponse(BaseModel):
    nbs: list[NBSRead]


class NBSResponse(BaseModel):
    nbs: NBSRead


class NBSAuthorisedProjectIdRequestModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # required, null clears the value
    authorised_project_id: ProjectId | None
