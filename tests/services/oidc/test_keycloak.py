import pytest

from moira.schemas import Entitlement
from moira.services.oidc.keycloak import HPCNRWEntitlementService


@pytest.fixture
def entitlement_service():
    return HPCNRWEntitlementService()


STAFF = (
    "urn:geant:dfn.de:idm.nrw:uni-selfkant:contextrole"
    ":rid=10000043-3:rname=hpc_support_staff"
    ":cid=01-02-000003:cname=Uni-Selfkant-HPC-Support"
)


MEMBER = (
    "urn:geant:dfn.de:idm.nrw:uni-selfkant:contextrole"
    ":rid=10000040-9:rname=hpc_project_member"
    ":cid=00-00-000001:cname=AC-SK-Computational-Sensing"
)


UNRELATED = "urn:mace:dir:entitlement:common-lib-terms#idp.uni-selfkant.example"


def test_parse_entitlement(entitlement_service):
    assert entitlement_service.parse_entitlement(STAFF) == Entitlement(
        site="uni-selfkant",
        rid="10000043-3",
        rname="hpc_support_staff",
        cid="01-02-000003",
        betreiberstandort="01",
        nbs="02",
        project="000003",
        cname="Uni-Selfkant-HPC-Support",
        authority=None,
    )


def test_parse_entitlement_with_authority(entitlement_service):
    entitlement = entitlement_service.parse_entitlement(
        f"{STAFF}#idp.uni-selfkant.example"
    )

    assert entitlement is not None
    assert entitlement.cname == "Uni-Selfkant-HPC-Support"
    assert entitlement.authority == "idp.uni-selfkant.example"


def test_parse_entitlement_keeps_leading_zeros(entitlement_service):
    entitlement = entitlement_service.parse_entitlement(MEMBER)

    assert entitlement is not None
    assert entitlement.betreiberstandort == "00"
    assert entitlement.nbs == "00"
    assert entitlement.project == "000001"


def test_parse_entitlement_cname_with_colon(entitlement_service):
    entitlement = entitlement_service.parse_entitlement(
        STAFF.replace("HPC-Support", "HPC:Support")
    )

    assert entitlement is not None
    assert entitlement.cname == "Uni-Selfkant-HPC:Support"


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
        pytest.param(
            STAFF.replace(":cname=Uni-Selfkant-HPC-Support", ""), id="no cname"
        ),
        pytest.param(
            STAFF.replace(
                ":rname=hpc_support_staff:cid=01-02-000003",
                ":cid=01-02-000003:rname=hpc_support_staff",
            ),
            id="swapped field order",
        ),
    ],
)
def test_parse_entitlement_rejects(entitlement, entitlement_service):
    assert entitlement_service.parse_entitlement(entitlement) is None


def test_parse_entitlements_skips_invalid_entries(entitlement_service):
    entitlements = entitlement_service.parse_entitlements([STAFF, UNRELATED, MEMBER])

    assert [entitlement.rid for entitlement in entitlements] == [
        "10000043-3",
        "10000040-9",
    ]


def test_parse_entitlements_empty(entitlement_service):
    assert entitlement_service.parse_entitlements([]) == []


def test_has_allowed_entitlements(entitlement_service):
    assert entitlement_service.has_allowed_entitlements(
        entitlement_service.parse_entitlements([MEMBER, STAFF])
    )


def test_has_allowed_entitlements_without_staff_role(entitlement_service):
    assert not entitlement_service.has_allowed_entitlements(
        entitlement_service.parse_entitlements([MEMBER])
    )


def test_has_allowed_entitlements_empty(entitlement_service):
    assert not entitlement_service.has_allowed_entitlements([])


def test_get_staff_entitlements_drops_other_roles(entitlement_service):
    # staff at one Betreiberstandort, PI at another: only the staff one counts
    pi = STAFF.replace("10000043-3", "10000041-7").replace("01-02", "05-02")

    staff_entitlements = entitlement_service.get_staff_entitlements(
        entitlement_service.parse_entitlements([pi, STAFF, MEMBER])
    )

    assert [entitlement.cid for entitlement in staff_entitlements] == ["01-02-000003"]


def test_get_staff_entitlements_keeps_all_staff_entitlements_in_order(
    entitlement_service,
):
    second = STAFF.replace("01-02", "04-02")

    staff_entitlements = entitlement_service.get_staff_entitlements(
        entitlement_service.parse_entitlements([second, STAFF])
    )

    assert [entitlement.betreiberstandort for entitlement in staff_entitlements] == [
        "04",
        "01",
    ]


def test_get_staff_entitlements_ignores_rname(entitlement_service):
    # the role is identified by its rid, the rname is only a label
    fake = MEMBER.replace("hpc_project_member", "hpc_support_staff")

    assert (
        entitlement_service.get_staff_entitlements(
            entitlement_service.parse_entitlements([fake])
        )
        == []
    )


def test_get_staff_entitlements_without_staff_role(entitlement_service):
    assert (
        entitlement_service.get_staff_entitlements(
            entitlement_service.parse_entitlements([MEMBER])
        )
        == []
    )


def test_get_staff_entitlements_empty(entitlement_service):
    assert entitlement_service.get_staff_entitlements([]) == []


def _role(rid: str, rname: str, cid: str) -> str:
    return (
        "urn:geant:dfn.de:idm.nrw:uni-selfkant:contextrole"
        f":rid={rid}:rname={rname}:cid={cid}:cname=Test"
    )


PI = _role("10000041-7", "hpc_project_pi", "01-01-123123")
PC = _role("10000042-5", "hpc_project_pc", "02-02-456456")


def test_has_allowed_entitlements_for_pi_and_pc(entitlement_service):
    for entitlement in (PI, PC):
        assert entitlement_service.has_allowed_entitlements(
            entitlement_service.parse_entitlements([entitlement])
        )


def test_get_project_entitlements_only_pi_and_pc(entitlement_service):
    entitlements = entitlement_service.get_project_entitlements(
        entitlement_service.parse_entitlements([STAFF, MEMBER, PI, PC])
    )

    assert [entitlement.rid for entitlement in entitlements] == [
        "10000041-7",
        "10000042-5",
    ]


def test_get_nbs_access_combines_staff_and_project_roles(entitlement_service):
    # STAFF: NBS 02 at provider 01; PI: NBS 01 at provider 01; PC: NBS 02 at provider 02
    entitlements = entitlement_service.parse_entitlements([STAFF, PI, PC, MEMBER])

    assert entitlement_service.get_nbs_access(entitlements) == {
        "01": ["01"],
        "02": ["01", "02"],
    }


def test_get_authorized_group_ids_collects_all_projects(entitlement_service):
    second = PI.replace("123123", "000042")
    duplicate = PC.replace("02-02", "01-01").replace("456456", "123123")

    result = entitlement_service.get_authorized_group_ids(
        entitlement_service.parse_entitlements([PI, second, duplicate, PC, MEMBER])
    )

    assert result == {"01": ["000042", "123123"], "02": ["456456"]}


def test_get_authorized_group_ids_staff_wins_for_same_nbs(entitlement_service):
    staff_nbs_01 = STAFF.replace("01-02-000003", "05-01-000000")

    result = entitlement_service.get_authorized_group_ids(
        entitlement_service.parse_entitlements([staff_nbs_01, PI, PC])
    )

    assert result == {"02": ["456456"]}


def test_get_authorized_group_ids_empty(entitlement_service):
    assert entitlement_service.get_authorized_group_ids([]) == {}
