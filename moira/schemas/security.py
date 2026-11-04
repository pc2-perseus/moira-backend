from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Token(BaseModel):
    iss: Literal["moira"] = "moira"
    sub: str = Field(min_length=1)
    iat: datetime
    exp: datetime
    auth_time: int
    name: str = Field(min_length=1)
    email: str = Field(min_length=1)
    nbs_access: dict[str, list[str]]
    # NBS code -> project IDs of the PI/PC entitlements. An NBS listed here is restricted
    # to the OrgUnit subtrees of these projects; an NBS missing here is fully accessible.
    authorised_project_ids: dict[str, list[str]] = Field(default_factory=dict)
    # id_for_cid of the Betreiberstandort this token acts for, unset for NBS users
    betreiberstandort: str | None = None
    renew_until: datetime | None = None


class Entitlement(BaseModel):
    site: str
    rid: str
    cid: str
    rname: str
    betreiberstandort: str
    nbs: str
    project: str
    cname: str
    authority: str | None = None


class User(BaseModel):
    name: str
    email: str
    nbs_access: dict[str, list[str]]
    authorised_project_ids: dict[str, list[str]] = Field(default_factory=dict)
    betreiberstandort: str | None = None


class NBSAccess(BaseModel):
    nbs_id: int
    betreiberstandort_codes: list[str]


class UserResponse(BaseModel):
    user: User
