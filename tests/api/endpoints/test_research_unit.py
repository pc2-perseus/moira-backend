from datetime import UTC, datetime

import pytest
from sqlmodel import select

from moira.models import (
    BetreiberStandort,
    Contingent,
    NBSContingent,
    OrgUnit,
    ResearchUnit,
    ResearchUnitToBetreiberStandort,
    Resource,
)
from moira.models.resource import ResourceType
from tests.services.jwt.helper import multi_nbs_headers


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


@pytest.mark.parametrize("parent", [None, 10])
def test_create_and_update_units(client, data, headers, tree, parent):
    body = {"name": "  New unit  ", "short_code": "  new  ", "parent_id": parent}
    query = {"nbs_id": data["nbs_01"]}
    response = client.post("/research-unit", params=query, headers=headers, json=body)
    assert response.status_code == 200
    unit = response.json()["research-unit"]
    assert unit["name"] == "New unit"
    assert unit["short_code"] == "new"
    assert unit["parent_id"] == parent
    assert unit["nbs_id"] == data["nbs_01"]

    response = client.put(
        f"/research-unit/{unit['id']}",
        params=query,
        headers=headers,
        json={"name": "Updated", "parent_id": parent},
    )
    assert response.status_code == 200
    updated = response.json()["research-unit"]
    assert updated == {**unit, "name": "Updated"}
    listed = client.get("/research-unit", params=query, headers=headers).json()[
        "research-units"
    ]
    assert updated in listed
    detail = client.get(f"/research-unit/{unit['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["research-unit"] == updated


def test_update_rejects_short_code(client, data, headers, tree):
    query = {"nbs_id": data["nbs_01"]}
    before = client.get("/research-unit/100", headers=headers).json()
    response = client.put(
        "/research-unit/100",
        params=query,
        headers=headers,
        json={"name": "Valid", "short_code": "changed"},
    )
    assert response.status_code == 422
    assert client.get("/research-unit/100", headers=headers).json() == before


def test_reject_research_unit_as_parent(client, data, headers, tree):
    response = client.post(
        "/research-unit",
        params={"nbs_id": data["nbs_01"]},
        headers=headers,
        json={"name": "Unit", "short_code": "u", "parent_id": 102},
    )
    assert response.status_code == 422


def test_research_deletion_cleans_links_and_preserves_parent(
    client, database_session, data, headers, tree
):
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
    for org_id, research_id in [(10, None), (None, 100), (None, 101), (None, 102)]:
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
    allocations = [
        phase.model_dump()
        for phase in database_session.exec(select(Contingent).order_by(Contingent.id))
    ]

    response = client.delete(
        "/research-unit/100", params={"nbs_id": data["nbs_01"]}, headers=headers
    )
    assert response.status_code == 204
    assert response.content == b""
    database_session.expire_all()
    assert database_session.get(ResearchUnit, 100) is None
    assert {
        link.research_unit_id
        for link in database_session.exec(select(ResearchUnitToBetreiberStandort))
    } == {101, 102, 103}
    assert len(database_session.exec(select(OrgUnit)).all()) == 5
    assert len(database_session.exec(select(BetreiberStandort)).all()) == 3
    assert [
        phase.model_dump()
        for phase in database_session.exec(select(Contingent).order_by(Contingent.id))
    ] == [phase for phase in allocations if phase["research_unit_id"] != 100]
    assert len(database_session.exec(select(NBSContingent)).all()) == 1
    assert len(database_session.exec(select(Resource)).all()) == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "x" * 256, "short_code": "r"},
        {"name": "Research", "short_code": "x" * 11},
        {"name": "Research", "short_code": "Res"},
        {"name": "Research", "short_code": "a-b"},
        {"name": "Research", "short_code": "a1"},
        {"name": "Research", "short_code": "r", "parent_id": 0},
    ],
)
def test_create_rejects_invalid_fields(client, data, headers, payload):
    response = client.post(
        "/research-unit",
        params={"nbs_id": data["nbs_01"]},
        headers=headers,
        json=payload,
    )
    assert response.status_code == 422


@pytest.mark.parametrize("method", ["put", "delete"])
def test_non_positive_path_id_is_rejected(client, data, headers, method):
    kwargs = {"json": {"name": "R"}} if method == "put" else {}
    response = getattr(client, method)(
        "/research-unit/0", params={"nbs_id": data["nbs_01"]}, headers=headers, **kwargs
    )
    assert response.status_code == 422


@pytest.mark.usefixtures("deletion_disabled")
@pytest.mark.parametrize("unit_id", [100, 99999])
def test_research_unit_deletion_can_be_disabled(
    client, database_session, data, headers, tree, audit_lines, unit_id
):
    response = client.delete(
        f"/research-unit/{unit_id}",
        params={"nbs_id": data["nbs_01"]},
        headers=headers,
    )
    assert response.status_code == 403
    database_session.expire_all()
    assert len(database_session.exec(select(ResearchUnit)).all()) == 4
    assert audit_lines() == []
