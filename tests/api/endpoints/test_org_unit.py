import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from moira.models import (
    NBS,
    BetreiberStandort,
    NBSToBetreiberStandort,
    OrgUnit,
    ResearchUnit,
    ResearchUnitToBetreiberStandort,
)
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
                short_code=f"O{id}",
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
                short_code=f"R{id}",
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


def test_units_are_limited_to_granted_nbs(database_session, data, client):
    units = []
    for nbs in ("nbs_01", "nbs_02"):
        org_unit = OrgUnit(name=f"O-{nbs}", short_code="O", nbs_id=data[nbs])
        database_session.add(org_unit)
        database_session.flush()
        research_unit = ResearchUnit(
            name=f"R-{nbs}", short_code="R", nbs_id=data[nbs], parent_id=org_unit.id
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
    database_session.add(OrgUnit(name="O", short_code="O", nbs_id=data["nbs_01"]))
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
    body = {"name": "  New unit  ", "short_code": "  NEW  ", "parent_id": parent}
    query = {"nbs_id": data["nbs_01"]}
    response = client.post("/org-unit", params=query, headers=headers, json=body)
    assert response.status_code == 200
    unit = response.json()["org-unit"]
    assert unit["name"] == "New unit"
    assert unit["short_code"] == "NEW"
    assert unit["parent_id"] == parent
    assert unit["nbs_id"] == data["nbs_01"]

    response = client.put(
        f"/org-unit/{unit['id']}",
        params=query,
        headers=headers,
        json={**body, "name": " Updated "},
    )
    assert response.status_code == 200
    updated = response.json()["org-unit"]
    assert updated == {**unit, "name": "Updated"}
    listed = client.get("/org-unit", params=query, headers=headers).json()["org-units"]
    assert updated in listed
    detail = client.get(f"/org-unit/{unit['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["org-unit"] == updated


def test_authorised_project_id_can_be_set_read_and_cleared(client, data, headers):
    query = {"nbs_id": data["nbs_01"]}
    body = {"name": "Org", "short_code": "O"}

    response = client.post("/org-unit", params=query, headers=headers, json=body)
    assert response.status_code == 200
    unit = response.json()["org-unit"]
    assert unit["authorised_project_id"] is None

    response = client.put(
        f"/org-unit/{unit['id']}",
        params=query,
        headers=headers,
        json={**body, "authorised_project_id": " 000001 "},
    )
    assert response.status_code == 200
    assert response.json()["org-unit"]["authorised_project_id"] == "000001"
    listed = client.get("/org-unit", params=query, headers=headers).json()["org-units"]
    assert [u["authorised_project_id"] for u in listed] == ["000001"]

    response = client.put(
        f"/org-unit/{unit['id']}", params=query, headers=headers, json=body
    )
    assert response.json()["org-unit"]["authorised_project_id"] is None

    response = client.post(
        "/org-unit",
        params=query,
        headers=headers,
        json={**body, "authorised_project_id": "000002"},
    )
    assert response.json()["org-unit"]["authorised_project_id"] == "000002"


def test_nbs_list_contains_authorised_project_id(database_session, data, client):
    nbs = database_session.get(NBS, data["nbs_01"])
    nbs.authorised_project_id = "000001"
    database_session.add(nbs)
    database_session.commit()

    response = client.get("/nbs", headers=multi_nbs_headers({"01": ["01"]}))

    assert response.status_code == 200
    assert [n["authorised_project_id"] for n in response.json()["nbs"]] == ["000001"]


def test_create_rejects_blank_name(client, data, headers):
    response = client.post(
        "/org-unit",
        params={"nbs_id": data["nbs_01"]},
        headers=headers,
        json={"name": " \t ", "short_code": "V"},
    )
    assert response.status_code == 422


def test_reject_research_unit_as_parent(client, data, headers, tree):
    response = client.post(
        "/org-unit",
        params={"nbs_id": data["nbs_01"]},
        headers=headers,
        json={"name": "Unit", "short_code": "U", "parent_id": 102},
    )
    assert response.status_code == 422


def test_reject_org_cycles(client, data, headers, tree):
    response = client.put(
        "/org-unit/10",
        params={"nbs_id": data["nbs_01"]},
        headers=headers,
        json={"name": "Org", "short_code": "O", "parent_id": 12},
    )
    assert response.status_code == 422


def test_org_deletion_removes_only_its_subtree(
    client, database_session, data, headers, tree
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


def test_failed_subtree_deletion_rolls_back_everything(
    client, database_session, data, headers, tree
):
    database_session.exec(
        text(
            "CREATE TRIGGER prevent_delete BEFORE DELETE ON orgunit WHEN OLD.id = 10 BEGIN SELECT RAISE(ABORT, 'Deletion failed'); END"
        )
    )
    database_session.commit()
    with pytest.raises(IntegrityError):
        client.delete(
            "/org-unit/10", params={"nbs_id": data["nbs_01"]}, headers=headers
        )
    database_session.expire_all()
    assert len(database_session.exec(select(OrgUnit)).all()) == 5
    assert len(database_session.exec(select(ResearchUnit)).all()) == 4
    assert (
        len(database_session.exec(select(ResearchUnitToBetreiberStandort)).all()) == 4
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "x" * 256, "short_code": "O"},
        {"name": "Org", "short_code": "x" * 65},
        {"name": "Org", "short_code": "O", "parent_id": 0},
        {"name": "Org", "short_code": "O", "authorised_project_id": ""},
        {"name": "Org", "short_code": "O", "authorised_project_id": "abc"},
        {"name": "Org", "short_code": "O", "authorised_project_id": "00001"},
        {"name": "Org", "short_code": "O", "authorised_project_id": "0000001"},
    ],
)
def test_create_rejects_invalid_fields(client, data, headers, payload):
    response = client.post(
        "/org-unit", params={"nbs_id": data["nbs_01"]}, headers=headers, json=payload
    )
    assert response.status_code == 422


@pytest.mark.parametrize("method", ["put", "delete"])
def test_non_positive_path_id_is_rejected(client, data, headers, method):
    kwargs = {"json": {"name": "Org", "short_code": "O"}} if method == "put" else {}
    response = getattr(client, method)(
        "/org-unit/0", params={"nbs_id": data["nbs_01"]}, headers=headers, **kwargs
    )
    assert response.status_code == 422
