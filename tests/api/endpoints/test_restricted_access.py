"""Access of PIs and PCs, who are restricted to OrgUnit subtrees by group ID."""

from datetime import UTC, datetime

import pytest
from dependency_injector.providers import Object

from moira.models import (
    NBS,
    Contingent,
    NBSContingent,
    OrgUnit,
    ResearchUnit,
    Resource,
)
from moira.models.resource import ResourceType
from tests.services.jwt.helper import create_jwt

NOW = datetime(2027, 3, 10, 14, 30, tzinfo=UTC)
START = datetime(2027, 1, 1, tzinfo=UTC)
END = datetime(2027, 12, 31, tzinfo=UTC)


@pytest.fixture(autouse=True)
def frozen_clock(container):
    with container.services.clock.override(Object(lambda: NOW)):
        yield


def restricted(group_ids: dict[str, list[str]], nbs_access=None):
    token = create_jwt(
        sub="pi",
        name="Pia Siegen",
        email="pi@example.com",
        nbs_access=nbs_access or {"01": ["01", "02"]},
        authorized_group_ids=group_ids,
    )
    return {"Authorization": f"Bearer {token}"}


STAFF = restricted({})


# Org units of NBS 01:     10 (111111) -> 11 (222222) -> 12
#                          20 (no project)   40 (333333)
# Org unit of NBS 02:      30 (111111)
# Research units:          100 below 10, 101 below 12, 102 without parent,
#                          103 below 20, 104 below 40
@pytest.fixture
def tree(database_session, data):
    for id, parent, nbs, project in [
        (10, None, "01", "111111"),
        (11, 10, "01", "222222"),
        (12, 11, "01", None),
        (20, None, "01", None),
        (40, None, "01", "333333"),
        (30, None, "02", "111111"),
    ]:
        database_session.add(
            OrgUnit(
                id=id,
                name=f"Org {id}",
                short_code="o"
                + str(id).translate(str.maketrans("0123456789", "abcdefghij")),
                nbs_id=data[f"nbs_{nbs}"],
                parent_id=parent,
                authorized_group_id=project,
            )
        )
        database_session.flush()
    for id, parent in [(100, 10), (101, 12), (102, None), (103, 20), (104, 40)]:
        database_session.add(
            ResearchUnit(
                id=id,
                name=f"Research {id}",
                short_code="r"
                + str(id).translate(str.maketrans("0123456789", "abcdefghij")),
                nbs_id=data["nbs_01"],
                parent_id=parent,
            )
        )
    database_session.commit()


def org_unit_ids(client, data, headers, nbs="nbs_01") -> set[int]:
    response = client.get("/org-unit", params={"nbs_id": data[nbs]}, headers=headers)
    assert response.status_code == 200
    return {unit["id"] for unit in response.json()["org-units"]}


def research_unit_ids(client, data, headers) -> set[int]:
    response = client.get(
        "/research-unit", params={"nbs_id": data["nbs_01"]}, headers=headers
    )
    assert response.status_code == 200
    return {unit["id"] for unit in response.json()["research-units"]}


def test_staff_sees_everything(client, data, tree):
    assert org_unit_ids(client, data, STAFF) == {10, 11, 12, 20, 40}
    assert research_unit_ids(client, data, STAFF) == {100, 101, 102, 103, 104}


def test_group_id_opens_its_subtree_including_nested_units(client, data, tree):
    headers = restricted({"01": ["111111"]})

    assert org_unit_ids(client, data, headers) == {10, 11, 12}
    assert research_unit_ids(client, data, headers) == {100, 101}


def test_nested_group_id_alone_opens_only_its_subtree(client, data, tree):
    headers = restricted({"01": ["222222"]})

    assert org_unit_ids(client, data, headers) == {11, 12}
    assert research_unit_ids(client, data, headers) == {101}


def test_several_projects_are_combined(client, data, tree):
    headers = restricted({"01": ["111111", "333333"]})

    assert org_unit_ids(client, data, headers) == {10, 11, 12, 40}
    assert research_unit_ids(client, data, headers) == {100, 101, 104}


def test_unknown_project_sees_nothing(client, data, tree):
    headers = restricted({"01": ["999999"]})

    assert org_unit_ids(client, data, headers) == set()
    assert research_unit_ids(client, data, headers) == set()


def test_group_id_does_not_open_other_nbs(client, data, tree):
    # 111111 also exists in NBS 02, but the user is only restricted in NBS 01
    headers = restricted({"01": ["111111"]}, nbs_access={"01": ["01"], "02": ["03"]})

    assert org_unit_ids(client, data, headers) == {10, 11, 12}
    assert org_unit_ids(client, data, headers, "nbs_02") == {30}

    headers = restricted({"02": ["111111"]}, nbs_access={"01": ["01"], "02": ["03"]})

    assert org_unit_ids(client, data, headers, "nbs_01") == {10, 11, 12, 20, 40}


def test_group_id_of_the_nbs_opens_all_units(client, database_session, data, tree):
    nbs = database_session.get(NBS, data["nbs_01"])
    nbs.authorized_group_id = "555555"
    database_session.add(nbs)
    database_session.commit()

    headers = restricted({"01": ["555555"]})

    assert org_unit_ids(client, data, headers) == {10, 11, 12, 20, 40}
    assert research_unit_ids(client, data, headers) == {100, 101, 102, 103, 104}


@pytest.mark.parametrize("path", ["/org-unit/10", "/research-unit/100"])
def test_direct_unit_reads_require_authentication(client, tree, path):
    assert client.get(path).status_code == 401


def test_research_units_of_org_unit(client, data, tree):
    headers = restricted({"01": ["111111"]})
    params = {"nbs_id": data["nbs_01"]}

    response = client.get("/org-unit/10/research-units", params=params, headers=headers)
    assert [unit["id"] for unit in response.json()["research-units"]] == [100]
    assert (
        client.get(
            "/org-unit/20/research-units", params=params, headers=headers
        ).status_code
        == 404
    )


def test_root_org_unit_can_be_changed_and_deleted(client, data, tree):
    headers = restricted({"01": ["111111"]})
    params = {"nbs_id": data["nbs_01"]}

    response = client.put(
        "/org-unit/10",
        params=params,
        headers=headers,
        json={
            "name": "Renamed",
            "authorized_group_id": "111111",
        },
    )
    assert response.status_code == 200
    assert response.json()["org-unit"]["name"] == "Renamed"

    assert (
        client.delete("/org-unit/12", params=params, headers=headers).status_code == 204
    )


def test_org_unit_outside_subtree_is_not_found(client, data, tree):
    headers = restricted({"01": ["111111"]})
    params = {"nbs_id": data["nbs_01"]}

    response = client.put(
        "/org-unit/20",
        params=params,
        headers=headers,
        json={"name": "X"},
    )
    assert response.status_code == 404
    assert (
        client.delete("/org-unit/20", params=params, headers=headers).status_code == 404
    )


def test_org_unit_can_only_be_created_inside_the_subtree(client, data, tree):
    headers = restricted({"01": ["111111"]})
    params = {"nbs_id": data["nbs_01"]}

    def create(parent_id):
        return client.post(
            "/org-unit",
            params=params,
            headers=headers,
            json={"name": "New", "short_code": "n", "parent_id": parent_id},
        )

    assert create(11).status_code == 200
    assert create(20).status_code == 422
    assert create(None).status_code == 422


def test_org_unit_cannot_be_moved_out_of_the_subtree(client, data, tree):
    headers = restricted({"01": ["111111"]})
    params = {"nbs_id": data["nbs_01"]}

    response = client.put(
        "/org-unit/11",
        params=params,
        headers=headers,
        json={"name": "Org 11", "parent_id": 20},
    )
    assert response.status_code == 422

    # a nested root below an outside parent keeps its parent
    headers = restricted({"01": ["222222"]})
    response = client.put(
        "/org-unit/11",
        params=params,
        headers=headers,
        json={"name": "Kept", "parent_id": 10},
    )
    assert response.status_code == 200


def test_staff_can_still_create_root_org_units(client, data, tree):
    response = client.post(
        "/org-unit",
        params={"nbs_id": data["nbs_01"]},
        headers=STAFF,
        json={"name": "Root", "short_code": "r"},
    )
    assert response.status_code == 200


def test_research_unit_changes_are_limited_to_the_subtree(client, data, tree):
    headers = restricted({"01": ["111111"]})
    params = {"nbs_id": data["nbs_01"]}

    def body(parent_id):
        return {"name": "R", "parent_id": parent_id}

    def create_body(parent_id):
        return {**body(parent_id), "short_code": "r"}

    assert (
        client.post(
            "/research-unit", params=params, headers=headers, json=create_body(10)
        ).status_code
        == 200
    )
    for parent_id in (20, None):
        assert (
            client.post(
                "/research-unit",
                params=params,
                headers=headers,
                json=create_body(parent_id),
            ).status_code
            == 422
        )
    assert (
        client.put(
            "/research-unit/100", params=params, headers=headers, json=body(20)
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/research-unit/103", params=params, headers=headers, json=body(10)
        ).status_code
        == 404
    )
    assert (
        client.delete("/research-unit/103", params=params, headers=headers).status_code
        == 404
    )
    assert (
        client.delete("/research-unit/101", params=params, headers=headers).status_code
        == 204
    )


def test_restricted_user_cannot_change_the_nbs_group_id(client, data, tree):
    url = f"/nbs/{data['nbs_01']}/authorized-group-id"

    response = client.put(
        url,
        headers=restricted({"01": ["111111"]}),
        json={"authorized_group_id": None},
    )
    assert response.status_code == 403

    response = client.put(url, headers=STAFF, json={"authorized_group_id": "000001"})
    assert response.status_code == 200


@pytest.fixture
def contingents(database_session, data, tree) -> dict[str, int]:
    resource = Resource(
        betreiberstandort_id=data["bs_01"],
        name="CPU",
        short_code="cpu",
        unit="h",
        unit_factor=1,
        type=ResourceType.CUMULATIVE,
    )
    database_session.add(resource)
    database_session.commit()
    nbs_contingent = NBSContingent(
        nbs_id=data["nbs_01"],
        betreiberstandort_id=data["bs_01"],
        resource_id=resource.id,
        value=1000,
        start_date=START,
        end_date=END,
    )
    database_session.add(nbs_contingent)
    database_session.commit()

    ids = {"nbs_contingent": nbs_contingent.id}
    for key, org_unit_id, research_unit_id in [
        ("org_10", 10, None),
        ("org_20", 20, None),
        ("research_100", None, 100),
        ("research_103", None, 103),
    ]:
        contingent = Contingent(
            nbs_contingent_id=nbs_contingent.id,
            org_unit_id=org_unit_id,
            research_unit_id=research_unit_id,
            start_date=START,
            end_date=END,
            relative_share=1,
        )
        database_session.add(contingent)
        database_session.commit()
        ids[key] = contingent.id
    return ids


def test_contingents_are_limited_to_the_subtree(client, data, contingents):
    headers = restricted({"01": ["111111"]})
    params = {"nbs_id": data["nbs_01"]}

    response = client.get("/contingent", params=params, headers=headers)
    assert response.status_code == 200
    assert {c["id"] for c in response.json()["contingents"]} == {
        contingents["org_10"],
        contingents["research_100"],
    }

    staff = client.get("/contingent", params=params, headers=STAFF)
    assert len(staff.json()["contingents"]) == 4

    for key, status in [("org_10", 200), ("research_100", 200), ("org_20", 404)]:
        response = client.get(
            f"/contingent/{contingents[key]}", params=params, headers=headers
        )
        assert response.status_code == status
    assert (
        client.get(
            f"/contingent/{contingents['research_103']}", params=params, headers=headers
        ).status_code
        == 404
    )


def test_contingents_can_only_be_assigned_inside_the_subtree(client, data, contingents):
    headers = restricted({"01": ["111111"]})

    def assign(**unit):
        return client.post(
            "/contingent",
            params={"nbs_id": data["nbs_01"]},
            headers=headers,
            json={
                "nbs_contingent_id": contingents["nbs_contingent"],
                "relative_share": 2,
                **unit,
            },
        )

    assert assign(org_unit_id=10).status_code == 200
    assert assign(research_unit_id=100).status_code == 200
    assert assign(org_unit_id=20).status_code == 422
    assert assign(research_unit_id=103).status_code == 422
