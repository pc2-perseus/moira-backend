import pytest

from moira.features.security.entitlements import (
    Entitlement,
    has_allowed_entitlements,
    parse_entitlement,
    parse_entitlements,
)

STAFF = (
    "urn:geant:dfn.de:idm.nrw:uni-siegen:contextrole"
    ":rid=10000043-3:rname=hpc_support_staff"
    ":cid=01-02-000003:cname=Uni-Siegen-HPC-Support"
)
# example from the HPC.nrw slides
MEMBER = (
    "urn:geant:dfn.de:idm.nrw:uni-siegen:contextrole"
    ":rid=10000040-9:rname=hpc_project_member"
    ":cid=00-00-000001:cname=AC-SI-Computational-Sensing"
)
UNRELATED = "urn:mace:dir:entitlement:common-lib-terms#idp.uni-siegen.example"


def test_parse_entitlement():
    assert parse_entitlement(STAFF) == Entitlement(
        site="uni-siegen",
        rid="10000043-3",
        rname="hpc_support_staff",
        cid="01-02-000003",
        betreiberstandort="01",
        nbs="02",
        project="000003",
        cname="Uni-Siegen-HPC-Support",
        authority=None,
    )


def test_parse_entitlement_with_authority():
    entitlement = parse_entitlement(f"{STAFF}#idp.uni-siegen.example")

    assert entitlement is not None
    assert entitlement.cname == "Uni-Siegen-HPC-Support"
    assert entitlement.authority == "idp.uni-siegen.example"


def test_parse_entitlement_keeps_leading_zeros():
    entitlement = parse_entitlement(MEMBER)

    assert entitlement is not None
    assert entitlement.betreiberstandort == "00"
    assert entitlement.nbs == "00"
    assert entitlement.project == "000001"


def test_parse_entitlement_cname_with_colon():
    entitlement = parse_entitlement(STAFF.replace("HPC-Support", "HPC:Support"))

    assert entitlement is not None
    assert entitlement.cname == "Uni-Siegen-HPC:Support"


@pytest.mark.parametrize(
    "entitlement",
    [
        pytest.param("", id="empty"),
        pytest.param(UNRELATED, id="unrelated entitlement"),
        pytest.param("a:b:c:d:e:f:g:h:i:j", id="ten arbitrary parts"),
        pytest.param(f"x{STAFF}", id="wrong prefix"),
        pytest.param(STAFF.replace("contextrole", "role"), id="not a context role"),
        pytest.param(STAFF.replace("rid=", "id="), id="wrong key name"),
        pytest.param(STAFF.replace("10000043-3", "1000043-3"), id="malformed rid"),
        pytest.param(STAFF.replace("01-02-000003", "1-2-3"), id="malformed cid"),
        pytest.param(STAFF.replace("01-02-000003", "01-02"), id="cid without project"),
        pytest.param(STAFF.replace(":cname=Uni-Siegen-HPC-Support", ""), id="no cname"),
        pytest.param(
            STAFF.replace(
                ":rname=hpc_support_staff:cid=01-02-000003",
                ":cid=01-02-000003:rname=hpc_support_staff",
            ),
            id="swapped field order",
        ),
    ],
)
def test_parse_entitlement_rejects(entitlement):
    assert parse_entitlement(entitlement) is None


def test_parse_entitlements_skips_invalid_entries():
    entitlements = parse_entitlements([STAFF, UNRELATED, MEMBER])

    assert [entitlement.rid for entitlement in entitlements] == [
        "10000043-3",
        "10000040-9",
    ]


def test_parse_entitlements_empty():
    assert parse_entitlements([]) == []


def test_has_allowed_entitlements():
    assert has_allowed_entitlements(parse_entitlements([MEMBER, STAFF]))


def test_has_allowed_entitlements_without_staff_role():
    assert not has_allowed_entitlements(parse_entitlements([MEMBER]))


def test_has_allowed_entitlements_empty():
    assert not has_allowed_entitlements([])
