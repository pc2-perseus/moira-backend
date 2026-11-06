from pydantic import BaseModel, ConfigDict

from moira.schemas.group_id import GroupId


class NBSRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    short_code: str
    id_for_cid: str
    authorized_group_id: str | None


class NBSListResponse(BaseModel):
    nbs: list[NBSRead]


class NBSResponse(BaseModel):
    nbs: NBSRead


class NBSAuthorizedGroupIdRequestModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    # required, null clears the value
    authorized_group_id: GroupId | None
