# ruff: noqa: F811
import re

from tests.api.endpoints.test_contingent import (  # noqa: F401
    NBS_HEADERS,
    create,
    frozen_clock,
    setup,
)
from tests.api.endpoints.test_resource import betreiberstandort_headers

ACTOR = 'actor="Multi NBS <multi@example.com>"'
TIMESTAMP = r"^\d{4}-\d{2}-\d{2}T[\d:.]+\+00:00 request=[0-9a-f]{12} "


def create_org_unit(client, data, name="Physics", parent_id=None):
    return client.post(
        "/org-unit",
        params={"nbs_id": data["nbs_01"]},
        headers=NBS_HEADERS,
        json={"name": name, "short_code": name[:3].lower(), "parent_id": parent_id},
    )


def test_org_unit_lifecycle_is_logged_with_old_and_new_values(
    client, data, audit_lines
):
    created = create_org_unit(client, data).json()["org-unit"]
    unit_id = created["id"]
    params = {"nbs_id": data["nbs_01"]}
    client.put(
        f"/org-unit/{unit_id}",
        params=params,
        headers=NBS_HEADERS,
        json={"name": "Chemistry", "short_code": "phy", "parent_id": None},
    )
    client.delete(f"/org-unit/{unit_id}", params=params, headers=NBS_HEADERS)

    insert, update, delete = audit_lines()
    for line in (insert, update, delete):
        assert re.match(TIMESTAMP, line)
        assert ACTOR in line
    assert f"INSERT orgunit#{unit_id} " in insert
    assert 'name: null -> "Physics"' in insert
    assert f"UPDATE orgunit#{unit_id} " in update
    assert 'name: "Physics" -> "Chemistry"' in update
    assert "short_code" not in update
    assert f"DELETE orgunit#{unit_id} " in delete
    assert 'name: "Chemistry" -> null' in delete


def test_unchanged_update_is_not_logged(client, data, audit_lines):
    unit_id = create_org_unit(client, data).json()["org-unit"]["id"]
    before = audit_lines()
    client.put(
        f"/org-unit/{unit_id}",
        params={"nbs_id": data["nbs_01"]},
        headers=NBS_HEADERS,
        json={"name": "Physics", "short_code": "phy", "parent_id": None},
    )

    assert audit_lines() == before


def test_rejected_and_read_requests_leave_no_trace(client, data, audit_lines):
    params = {"nbs_id": data["nbs_01"]}
    client.get("/org-unit", params=params, headers=NBS_HEADERS)
    unknown_parent = create_org_unit(client, data, parent_id=99999)
    unknown_unit = client.delete("/org-unit/99999", params=params, headers=NBS_HEADERS)

    assert unknown_parent.status_code >= 400
    assert unknown_unit.status_code == 404
    assert audit_lines() == []


def test_cascaded_deletes_are_logged(client, data, audit_lines):
    params = {"nbs_id": data["nbs_01"]}
    parent_id = create_org_unit(client, data).json()["org-unit"]["id"]
    child_id = create_org_unit(client, data, name="Optics", parent_id=parent_id).json()[
        "org-unit"
    ]["id"]
    client.delete(f"/org-unit/{parent_id}", params=params, headers=NBS_HEADERS)

    deletes = [line for line in audit_lines() if " DELETE " in line]
    assert any(f"DELETE orgunit#{parent_id} " in line for line in deletes)
    assert any(f"DELETE orgunit#{child_id} " in line for line in deletes)


def test_research_unit_changes_are_logged(client, data, audit_lines):
    params = {"nbs_id": data["nbs_01"]}
    created = client.post(
        "/research-unit",
        params=params,
        headers=NBS_HEADERS,
        json={"name": "Lab", "short_code": "lab", "parent_id": None},
    )
    unit_id = created.json()["research-unit"]["id"]
    client.delete(f"/research-unit/{unit_id}", params=params, headers=NBS_HEADERS)

    insert, delete = audit_lines()
    assert f"INSERT researchunit#{unit_id} " in insert
    assert f"DELETE researchunit#{unit_id} " in delete


def test_nbs_contingent_update_is_logged(client, data, setup, audit_lines):
    nbs_contingent_id = setup["nbs_contingent"]
    stored = client.get(
        f"/nbs-contingent/{nbs_contingent_id}",
        headers=betreiberstandort_headers("01"),
    ).json()["nbs_contingent"]
    updated = client.put(
        f"/nbs-contingent/{nbs_contingent_id}",
        headers=betreiberstandort_headers("01"),
        json={
            "nbs_id": stored["nbs_id"],
            "resource_id": stored["resource_id"],
            "value": stored["value"] + 1,
            "start_date": stored["start_date"],
            "end_date": stored["end_date"],
        },
    )

    assert updated.status_code == 200
    (line,) = audit_lines()
    assert f"UPDATE nbscontingent#{nbs_contingent_id} " in line
    assert f"value: {stored['value']} -> {stored['value'] + 1}" in line


def test_contingent_assignment_is_logged_on_business_and_row_level(
    client,
    data,
    setup,
    audit_lines,
):
    create(client, data, setup, relative_share=1)
    create(client, data, setup, relative_share=1, org_unit_id=setup["org_b"])
    first = audit_lines()
    assert any("CONTINGENT_ASSIGN" in line for line in first)
    assert any("INSERT contingent#" in line for line in first)

    # the first unit already runs after the second request? no: both start tomorrow
    # and are pending, so the change updates the pending phase in place
    create(client, data, setup, relative_share=3)
    lines = audit_lines()[len(first) :]
    assign = next(line for line in lines if "CONTINGENT_ASSIGN" in line)
    assert f"org_unit#{setup['org_a']}" in assign
    assert "relative_share: 1 -> 3" in assign
    assert any("UPDATE contingent#" in line for line in lines)
    request_ids = {line.split()[1] for line in lines}
    assert len(request_ids) == 1


def test_contingent_removal_is_logged(client, data, setup, audit_lines):
    create(client, data, setup, relative_share=2)
    before = audit_lines()
    client.delete(
        "/contingent",
        params={
            "nbs_id": data["nbs_01"],
            "nbs_contingent_id": setup["nbs_contingent"],
            "org_unit_id": setup["org_a"],
        },
        headers=NBS_HEADERS,
    )

    removal = audit_lines()[len(before) :]
    remove = next(line for line in removal if "CONTINGENT_REMOVE" in line)
    assert "relative_share: 2 -> null" in remove
    assert any("DELETE contingent#" in line for line in removal)
