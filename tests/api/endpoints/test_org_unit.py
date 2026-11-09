from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from moira.models import (
    NBS,
    BetreiberStandort,
    Contingent,
    NBSContingent,
    NBSToBetreiberStandort,
    OrgUnit,
    ResearchUnit,
    ResearchUnitToBetreiberStandort,
    Resource,
)
from moira.models.resource import ResourceType
from tests.services.jwt.helper import create_jwt, multi_nbs_headers


@pytest.fixture
def headers():
    return multi_nbs_headers({"01": ["01"]})


@pytest.fixture
def tree(database_session, data):
    for id, parent, nbs in [
        (10, None, "01"),
        (11, 10, "01"),
        (12, 11, "01"),
        (20, None, "01"),
        (30, None, "02"),
    ]:
        database_session.add(
            OrgUnit(
                id=id,
                name=f"Org {id}",
                short_code="o"
                + str(id).translate(str.maketrans("0123456789", "abcdefghij")),
                nbs_id=data[f"nbs_{nbs}"],
                parent_id=parent,
            )
        )
        database_session.flush()
    for id, parent, nbs, provider in [
        (100, 10, "01", "01"),
        (101, 12, "01", "01"),
        (102, None, "01", "01"),
        (103, 30, "02", "03"),
    ]:
        database_session.add(
            ResearchUnit(
                id=id,
                name=f"Research {id}",
                short_code="r"
                + str(id).translate(str.maketrans("0123456789", "abcdefghij")),
                nbs_id=data[f"nbs_{nbs}"],
                parent_id=parent,
            )
        )
        database_session.flush()
        database_session.add(
            ResearchUnitToBetreiberStandort(
                research_unit_id=id,
                betreiberstandort_id=data[f"bs_{provider}"],
                cid=f"{provider}-{nbs}-{id:06d}",
            )
        )
    database_session.commit()


@pytest.fixture
def allocations(database_session, data, tree):
    resource = Resource(
        betreiberstandort_id=data["bs_01"],
        name="CPU",
        short_code="cpu",
        unit="h",
        unit_factor=1,
        type=ResourceType.CUMULATIVE,
    )
    database_session.add(resource)
    database_session.flush()
    budget = NBSContingent(
        nbs_id=data["nbs_01"],
        betreiberstandort_id=data["bs_01"],
        resource_id=resource.id,
        value=1000,
        start_date=datetime(2025, 1, 1, tzinfo=UTC),
        end_date=datetime(2028, 1, 1, tzinfo=UTC),
    )
    database_session.add(budget)
    database_session.flush()
    for org_id, research_id in [
        (10, None),
        (11, None),
        (12, None),
        (20, None),
        (None, 100),
        (None, 101),
        (None, 102),
    ]:
        for year in (2025, 2026, 2027):
            database_session.add(
                Contingent(
                    nbs_contingent_id=budget.id,
                    org_unit_id=org_id,
                    research_unit_id=research_id,
                    relative_share=1,
                    start_date=datetime(year, 1, 1, tzinfo=UTC),
                    end_date=datetime(year + 1, 1, 1, tzinfo=UTC),
                )
            )
    database_session.commit()

    return [
        phase.model_dump()
        for phase in database_session.exec(select(Contingent).order_by(Contingent.id))
    ]


def test_units_are_limited_to_granted_nbs(database_session, data, client):
    units = []
    for nbs in ("nbs_01", "nbs_02"):
        org_unit = OrgUnit(name=f"O-{nbs}", short_code="o", nbs_id=data[nbs])
        database_session.add(org_unit)
        database_session.flush()
        research_unit = ResearchUnit(
            name=f"R-{nbs}", short_code="r", nbs_id=data[nbs], parent_id=org_unit.id
        )
        database_session.add(research_unit)
        database_session.flush()
        units.append((org_unit, research_unit))
    database_session.commit()

    token = create_jwt(
        sub="test",
        name="Service",
        email="service@example.com",
        nbs_access={"01": ["01"]},
    )
    headers = {"Authorization": f"Bearer {token}"}

    for org_unit, research_unit in units:
        expected = 200 if org_unit.nbs_id == data["nbs_01"] else 403
        for path in (
            f"/nbs/{org_unit.nbs_id}",
            f"/org-unit/{org_unit.id}",
            f"/research-unit/{research_unit.id}",
        ):
            assert client.get(path, headers=headers).status_code == expected
    for endpoint in ("/nbs", "/org-unit", "/research-unit"):
        assert client.get(f"{endpoint}/9999", headers=headers).status_code == 404
        assert client.get(f"{endpoint}/0", headers=headers).status_code == 422

    response = client.get(
        "/org-unit", params={"nbs_id": data["nbs_01"]}, headers=headers
    )
    assert response.status_code == 200
    assert [unit["name"] for unit in response.json()["org-units"]] == ["O-nbs_01"]

    response = client.get(
        "/research-unit", params={"nbs_id": data["nbs_01"]}, headers=headers
    )
    assert response.status_code == 200
    assert [unit["name"] for unit in response.json()["research-units"]] == ["R-nbs_01"]

    assert (
        client.get(
            "/org-unit", params={"nbs_id": data["nbs_02"]}, headers=headers
        ).status_code
        == 403
    )

    token = create_jwt(
        sub="test",
        name="Service",
        email="service@example.com",
        nbs_access={"02": ["03"]},
    )
    response = client.get(
        "/org-unit",
        params={"nbs_id": data["nbs_02"]},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert [unit["name"] for unit in response.json()["org-units"]] == ["O-nbs_02"]


def test_token_without_nbs_grants_cannot_access_units(database_session, data, client):
    database_session.add(OrgUnit(name="O", short_code="o", nbs_id=data["nbs_01"]))
    database_session.commit()

    token = create_jwt(
        sub="test", name="Service", email="service@example.com", nbs_access={}
    )
    headers = {"Authorization": f"Bearer {token}"}

    response = client.get("/nbs", headers=headers)
    assert response.status_code == 200
    assert response.json() == {"nbs": []}
    assert client.get(f"/nbs/{data['nbs_01']}", headers=headers).status_code == 403

    for endpoint in ("/org-unit", "/research-unit"):
        response = client.get(
            endpoint, params={"nbs_id": data["nbs_01"]}, headers=headers
        )
        assert response.status_code == 403


def test_betreiberstandort_lists_all_assigned_nbs(database_session, data, client):
    database_session.add(
        NBSToBetreiberStandort(
            nbs_id=data["nbs_02"], betreiberstandort_id=data["bs_01"]
        )
    )
    database_session.commit()

    token = create_jwt(
        sub="test",
        name="Standort",
        email="standort@example.com",
        nbs_access={},
        betreiberstandort="01",
    )
    response = client.get("/nbs", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert [nbs["id"] for nbs in response.json()["nbs"]] == [
        data["nbs_01"],
        data["nbs_02"],
    ]
    for site in response.json()["nbs"]:
        detail = client.get(
            f"/nbs/{site['id']}", headers={"Authorization": f"Bearer {token}"}
        )
        assert detail.status_code == 200
        assert detail.json()["nbs"] == site


@pytest.mark.parametrize("parent", [None, 10])
def test_create_and_update_units(client, data, headers, tree, parent):
    body = {"name": "  New unit  ", "short_code": "  new  ", "parent_id": parent}
    query = {"nbs_id": data["nbs_01"]}
    response = client.post("/org-unit", params=query, headers=headers, json=body)
    assert response.status_code == 200
    unit = response.json()["org-unit"]
    assert unit["name"] == "New unit"
    assert unit["short_code"] == "new"
    assert unit["parent_id"] == parent
    assert unit["nbs_id"] == data["nbs_01"]

    response = client.put(
        f"/org-unit/{unit['id']}",
        params=query,
        headers=headers,
        json={"name": "Updated", "parent_id": parent},
    )
    assert response.status_code == 200
    updated = response.json()["org-unit"]
    assert updated == {**unit, "name": "Updated"}
    listed = client.get("/org-unit", params=query, headers=headers).json()["org-units"]
    assert updated in listed
    detail = client.get(f"/org-unit/{unit['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["org-unit"] == updated


def test_authorized_group_id_can_be_set_read_and_cleared(client, data, headers):
    query = {"nbs_id": data["nbs_01"]}
    body = {"name": "Org", "short_code": "o"}

    response = client.post("/org-unit", params=query, headers=headers, json=body)
    assert response.status_code == 200
    unit = response.json()["org-unit"]
    assert unit["authorized_group_id"] is None

    response = client.put(
        f"/org-unit/{unit['id']}",
        params=query,
        headers=headers,
        json={"name": "Org", "authorized_group_id": " 000001 "},
    )
    assert response.status_code == 200
    assert response.json()["org-unit"]["authorized_group_id"] == "000001"
    listed = client.get("/org-unit", params=query, headers=headers).json()["org-units"]
    assert [u["authorized_group_id"] for u in listed] == ["000001"]

    response = client.put(
        f"/org-unit/{unit['id']}",
        params=query,
        headers=headers,
        json={"name": "Org"},
    )
    assert response.json()["org-unit"]["authorized_group_id"] is None

    response = client.post(
        "/org-unit",
        params=query,
        headers=headers,
        json={**body, "short_code": "p", "authorized_group_id": "000002"},
    )
    assert response.json()["org-unit"]["authorized_group_id"] == "000002"


def test_nbs_list_contains_authorized_group_id(database_session, data, client):
    nbs = database_session.get(NBS, data["nbs_01"])
    nbs.authorized_group_id = "000001"
    database_session.add(nbs)
    database_session.commit()

    response = client.get("/nbs", headers=multi_nbs_headers({"01": ["01"]}))

    assert response.status_code == 200
    assert [n["authorized_group_id"] for n in response.json()["nbs"]] == ["000001"]


def test_create_rejects_blank_name(client, data, headers):
    response = client.post(
        "/org-unit",
        params={"nbs_id": data["nbs_01"]},
        headers=headers,
        json={"name": " \t ", "short_code": "v"},
    )
    assert response.status_code == 422


def test_reject_research_unit_as_parent(client, data, headers, tree):
    response = client.post(
        "/org-unit",
        params={"nbs_id": data["nbs_01"]},
        headers=headers,
        json={"name": "Unit", "short_code": "u", "parent_id": 102},
    )
    assert response.status_code == 422


def test_reject_org_cycles(client, data, headers, tree):
    response = client.put(
        "/org-unit/10",
        params={"nbs_id": data["nbs_01"]},
        headers=headers,
        json={"name": "Org", "parent_id": 12},
    )
    assert response.status_code == 422


def test_org_deletion_removes_only_its_subtree(
    client, database_session, data, headers, allocations
):
    response = client.delete(
        "/org-unit/10", params={"nbs_id": data["nbs_01"]}, headers=headers
    )
    assert response.status_code == 204
    assert response.content == b""
    database_session.expire_all()
    assert {unit.id for unit in database_session.exec(select(OrgUnit))} == {20, 30}
    assert {unit.id for unit in database_session.exec(select(ResearchUnit))} == {
        102,
        103,
    }
    assert {
        link.research_unit_id
        for link in database_session.exec(select(ResearchUnitToBetreiberStandort))
    } == {102, 103}
    assert len(database_session.exec(select(NBS)).all()) == 2
    assert len(database_session.exec(select(BetreiberStandort)).all()) == 3
    assert len(database_session.exec(select(NBSToBetreiberStandort)).all()) == 3
    assert [
        phase.model_dump()
        for phase in database_session.exec(select(Contingent).order_by(Contingent.id))
    ] == [
        phase
        for phase in allocations
        if phase["org_unit_id"] == 20 or phase["research_unit_id"] == 102
    ]
    assert len(database_session.exec(select(NBSContingent)).all()) == 1
    assert len(database_session.exec(select(Resource)).all()) == 1


def test_failed_subtree_deletion_rolls_back_everything(
    client, database_session, data, headers, allocations
):
    database_session.exec(
        text(
            "CREATE TRIGGER prevent_delete BEFORE DELETE ON orgunit WHEN OLD.id = 10 BEGIN SELECT RAISE(ABORT, 'Deletion failed'); END"
        )
    )
    database_session.commit()
    with pytest.raises(IntegrityError, match="Deletion failed"):
        client.delete(
            "/org-unit/10", params={"nbs_id": data["nbs_01"]}, headers=headers
        )
    database_session.expire_all()
    assert len(database_session.exec(select(OrgUnit)).all()) == 5
    assert len(database_session.exec(select(ResearchUnit)).all()) == 4
    assert (
        len(database_session.exec(select(ResearchUnitToBetreiberStandort)).all()) == 4
    )
    assert [
        phase.model_dump()
        for phase in database_session.exec(select(Contingent).order_by(Contingent.id))
    ] == allocations


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "x" * 256, "short_code": "o"},
        {"name": "Org", "short_code": "x" * 11},
        {"name": "Org", "short_code": "Org"},
        {"name": "Org", "short_code": "a-b"},
        {"name": "Org", "short_code": "a1"},
        {"name": "Org", "short_code": "o", "parent_id": 0},
        {"name": "Org", "short_code": "o", "authorized_group_id": ""},
        {"name": "Org", "short_code": "o", "authorized_group_id": "abc"},
        {"name": "Org", "short_code": "o", "authorized_group_id": "00001"},
        {"name": "Org", "short_code": "o", "authorized_group_id": "0000001"},
    ],
)
def test_create_rejects_invalid_fields(client, data, headers, payload):
    response = client.post(
        "/org-unit", params={"nbs_id": data["nbs_01"]}, headers=headers, json=payload
    )
    assert response.status_code == 422


@pytest.mark.parametrize("method", ["put", "delete"])
def test_non_positive_path_id_is_rejected(client, data, headers, method):
    kwargs = {"json": {"name": "Org"}} if method == "put" else {}
    response = getattr(client, method)(
        "/org-unit/0", params={"nbs_id": data["nbs_01"]}, headers=headers, **kwargs
    )
    assert response.status_code == 422


@pytest.mark.usefixtures("deletion_disabled")
@pytest.mark.parametrize("unit_id", [10, 99999])
def test_org_unit_deletion_can_be_disabled(
    client, database_session, data, headers, tree, audit_lines, unit_id
):
    response = client.delete(
        f"/org-unit/{unit_id}", params={"nbs_id": data["nbs_01"]}, headers=headers
    )
    # the same answer for existing and unknown ids, so nothing leaks about existing units
    assert response.status_code == 403
    database_session.expire_all()
    assert len(database_session.exec(select(OrgUnit)).all()) == 5
    assert audit_lines() == []


@pytest.mark.parametrize("model", [OrgUnit, ResearchUnit])
@pytest.mark.parametrize("short_code", ["", "Abc", "a1", "a-b", "x" * 11])
def test_database_rejects_invalid_short_code(database_session, data, model, short_code):
    database_session.add(model(name="X", short_code=short_code, nbs_id=data["nbs_01"]))
    with pytest.raises(IntegrityError):
        database_session.commit()


def _post(client, headers, kind, nbs_id, short_code):
    return client.post(
        f"/{kind}",
        params={"nbs_id": nbs_id},
        headers=headers,
        json={"name": "Dup", "short_code": short_code},
    )


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("org-unit", "org-unit"),
        ("research-unit", "research-unit"),
        ("org-unit", "research-unit"),
        ("research-unit", "org-unit"),
    ],
)
def test_short_code_is_unique_within_an_nbs(client, data, headers, first, second):
    assert _post(client, headers, first, data["nbs_01"], "dup").status_code == 200

    response = _post(client, headers, second, data["nbs_01"], "dup")

    assert response.status_code == 422
    assert "Short code already exists" in response.json()["detail"]


@pytest.mark.parametrize("first", ["org-unit", "research-unit"])
@pytest.mark.parametrize("second", ["org-unit", "research-unit"])
def test_short_code_can_be_reused_in_another_nbs(client, data, first, second):
    headers = multi_nbs_headers({"01": ["01"], "02": ["01"]})
    assert _post(client, headers, first, data["nbs_01"], "dup").status_code == 200

    assert _post(client, headers, second, data["nbs_02"], "dup").status_code == 200


@pytest.mark.parametrize("kind", ["org-unit", "research-unit"])
def test_short_code_cannot_be_sent_on_update(client, data, headers, kind):
    created = _post(client, headers, kind, data["nbs_01"], "fixed").json()[kind]

    response = client.put(
        f"/{kind}/{created['id']}",
        params={"nbs_id": data["nbs_01"]},
        headers=headers,
        json={"name": "Renamed", "short_code": "fixed"},
    )

    assert response.status_code == 422
    assert (
        client.get(f"/{kind}/{created['id']}", headers=headers).json()[kind] == created
    )


@pytest.mark.parametrize("model", [OrgUnit, ResearchUnit])
@pytest.mark.parametrize("other", [OrgUnit, ResearchUnit])
def test_database_rejects_duplicate_short_code_in_an_nbs(
    database_session, data, model, other
):
    database_session.add(other(name="A", short_code="dup", nbs_id=data["nbs_01"]))
    database_session.commit()

    database_session.add(model(name="B", short_code="dup", nbs_id=data["nbs_01"]))
    with pytest.raises(IntegrityError):
        database_session.commit()
    database_session.rollback()

    database_session.add(model(name="C", short_code="dup", nbs_id=data["nbs_02"]))
    database_session.commit()


@pytest.mark.parametrize("model", [OrgUnit, ResearchUnit])
def test_database_rejects_short_code_change(database_session, data, model):
    unit = model(name="A", short_code="first", nbs_id=data["nbs_01"])
    database_session.add(unit)
    database_session.commit()

    unit.short_code = "second"
    database_session.add(unit)
    with pytest.raises(IntegrityError):
        database_session.commit()
