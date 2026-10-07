from pydantic import BaseModel, Field

ALLOWED_RID = "10000043-3"

# index for fields in entitlement string
SITE = 4
RID = 6
RNAME = 7
CID = 8
CNAME = 9


class Entitlement(BaseModel):
    site: str
    rid: str = Field(pattern=r"^[0-9]{8}-[0-9]$")
    cid: str = Field(pattern=r"^[0-9]{2}-[0-9]{2}-[0-9]{6}$")
    rname: str
    betreiberstandort: str
    nbs: str
    project: str
    cname: str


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
    # 'urn:geant:dfn.de:idm.nrw:uni-siegen:contextrole:rid=10000043-3:rname=hpc_support_staff:cid=01-01-000000:cname=Uni-Siegen-HPC-Support#idp.uni-siegen.example'
    split_entitlement = entitlement.split(":")

    # if entitlement has the wrong number of elements return
    if len(split_entitlement) != 10:
        return None

    site = split_entitlement[SITE]
    rid = split_entitlement[RID].split("=")[1]
    cid = split_entitlement[CID].split("=")[1]
    rname = split_entitlement[RNAME].split("=")[1]
    cname = split_entitlement[CNAME].split("=")[1]

    betreiberstandort = cid.split("-")[0]
    nbs = cid.split("-")[1]
    project = cid.split("-")[2]

    parsed_entitlement = Entitlement(
        site=site,
        rid=rid,
        cid=cid,
        rname=rname,
        betreiberstandort=betreiberstandort,
        nbs=nbs,
        project=project,
        cname=cname,
    )

    return parsed_entitlement


def has_allowed_entitlements(entitlements: list[Entitlement]) -> bool:
    for entitlement in entitlements:
        if entitlement.rid == ALLOWED_RID:
            return True

    return False
