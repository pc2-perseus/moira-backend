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
    # project IDs the user is restricted to, None for full access to the NBS
    authorised_project_ids: list[str] | None = None


class UnitAccess(BaseModel):
    """The OrgUnits and ResearchUnits of one NBS a user may see and change."""

    nbs_id: int
    # IDs of the accessible OrgUnits (subtrees), None for all units of the NBS
    org_unit_ids: frozenset[int] | None = None

    @property
    def is_full(self) -> bool:
        return self.org_unit_ids is None

    def allows_org_unit(self, org_unit_id: int | None) -> bool:
        """Root level (None) is only accessible with full access."""
        if self.org_unit_ids is None:
            return True
        return org_unit_id is not None and org_unit_id in self.org_unit_ids

    def allows_research_unit(self, parent_id: int | None) -> bool:
        """A ResearchUnit is accessible through its parent OrgUnit."""
        return self.allows_org_unit(parent_id)

    def allows_contingent(
        self, org_unit_id: int | None, research_unit_parent_id: int | None
    ) -> bool:
        if org_unit_id is not None:
            return self.allows_org_unit(org_unit_id)
        return self.allows_research_unit(research_unit_parent_id)


class UserResponse(BaseModel):
    user: User
