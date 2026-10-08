import re

from pydantic import BaseModel

ALLOWED_RID = "10000043-3"

# urn:geant:dfn.de:idm.nrw:<site>:contextrole:rid=<rid>:rname=<rname>:cid=<cid>:cname=<cname>[#<authority>]
# the group names match the fields of Entitlement
ENTITLEMENT_PATTERN = re.compile(
    r"urn:geant:dfn\.de:idm\.nrw:(?P<site>[^:]+):contextrole"
    r":rid=(?P<rid>[0-9]{8}-[0-9])"
    r":rname=(?P<rname>[^:]+)"
    r":cid=(?P<cid>(?P<betreiberstandort>[0-9]{2})-(?P<nbs>[0-9]{2})-(?P<project>[0-9]{6}))"
    r":cname=(?P<cname>[^#]+)"
    r"(?:#(?P<authority>.+))?"
)


class Entitlement(BaseModel):
    site: str
    rid: str
    cid: str
    rname: str
    betreiberstandort: str
    nbs: str
    project: str
    cname: str
    # hostname of the home IdP, appended by the CAAI
    authority: str | None = None


def parse_entitlements(entitlements: list) -> list[Entitlement]:

    # 'eduperson_entitlement': ['urn:geant:dfn.de:idm.nrw:uni-siegen:contextrole:rid=10000043-3:rname=hpc_support_staff:cid=01-01-000000:cname=Uni-Siegen-HPC-Support#idp.uni-siegen.example', 'urn:geant:dfn.de:idm.nrw:uni-siegen:contextrole:rid=10000043-3:rname=hpc_support_staff:cid=02-01-000000:cname=Uni-Siegen-HPC-Support#idp.uni-siegen.example', 'urn:mace:dir:entitlement:common-lib-terms#idp.uni-siegen.example']
    parsed_entitlements = []

    for entitlement in entitlements:
        parsed = parse_entitlement(entitlement)
        if parsed:
            parsed_entitlements.append(parsed)

    return parsed_entitlements


def parse_entitlement(entitlement: str) -> Entitlement | None:
    # 'urn:geant:dfn.de:idm.nrw:uni-siegen:contextrole:rid=10000043-3:rname=hpc_support_staff:cid=01-01-000000:cname=Uni-Siegen-HPC-Support#idp.uni-siegen.example'
    match = ENTITLEMENT_PATTERN.fullmatch(entitlement)

    # not a context role entitlement
    if match is None:
        return None

    return Entitlement(**match.groupdict())


def has_allowed_entitlements(entitlements: list[Entitlement]) -> bool:
    for entitlement in entitlements:
        if _is_staff_rid(entitlement.rid):
            return True

    return False


def get_staff_entitlements(entitlements: list[Entitlement]) -> list[Entitlement]:
    staff_entitlements = []
    for entitlement in entitlements:
        if _is_staff_rid(entitlement.rid):
            staff_entitlements.append(entitlement)

    return staff_entitlements


def _is_staff_rid(rid: str) -> bool:
    return rid == ALLOWED_RID
