from datetime import UTC, datetime

import pytest

from moira.models import Contingent, NBSContingent, OrgUnit, Resource
from moira.models.resource import ResourceType
from tests.api.endpoints.test_resource import betreiberstandort_headers
from tests.services.jwt.helper import multi_nbs_headers

START = datetime(2027, 1, 1, tzinfo=UTC)
END = datetime(2027, 12, 31, tzinfo=UTC)


@pytest.fixture
def resources(database_session, data) -> dict[str, int]:
    entries = {
        code: Resource(
            betreiberstandort_id=data[f"bs_{code}"],
            name=f"R-{code}",
            short_code="cpu",
            unit="h",
            unit_factor=1,
            type=ResourceType.CUMULATIVE,
        )
        for code in ("01", "02", "03")
    }
    database_session.add_all(entries.values())
    database_session.commit()
    return {code: entry.id for code, entry in entries.items()}


@pytest.fixture
def contingents(database_session, data, resources) -> dict[str, int]:
    # (key, nbs, betreiberstandort)
    entries = {
        key: NBSContingent(
            nbs_id=data[f"nbs_{nbs}"],
            betreiberstandort_id=data[f"bs_{bs}"],
            resource_id=resources[bs],
            value=100,
            start_date=START,
            end_date=END,
        )
        for key, nbs, bs in [
            ("n1b1", "01", "01"),
            ("n1b2", "01", "02"),
            ("n2b3", "02", "03"),
        ]
    }
    database_session.add_all(entries.values())
    database_session.commit()
    return {key: entry.id for key, entry in entries.items()}


def ids(response) -> list[int]:
    return [entry["id"] for entry in response.json()["nbs_contingents"]]


def body(data, resources, bs="01", nbs="01", **overrides):
    return {
        "nbs_id": data[f"nbs_{nbs}"],
        "resource_id": resources[bs],
        "value": 50,
        "start_date": "2027-01-01T00:00:00Z",
        "end_date": "2027-06-01T00:00:00Z",
        **overrides,
    }


def test_betreiberstandort_lists_only_own(client, data, contingents):
    response = client.get("/nbs-contingent", headers=betreiberstandort_headers("01"))
    assert response.status_code == 200
    assert ids(response) == [contingents["n1b1"]]


def test_nbs_lists_contingents_of_granted_betreiberstandorte(client, data, contingents):
    response = client.get(
        "/nbs-contingent",
        params={"nbs_id": data["nbs_01"]},
        headers=multi_nbs_headers({"01": ["01"]}),
    )
    assert ids(response) == [contingents["n1b1"]]


def test_nbs_needs_nbs_id_and_access(client, data, contingents):
    headers = multi_nbs_headers({"01": ["01", "02"]})
    assert client.get("/nbs-contingent", headers=headers).status_code == 422
    assert (
        client.get(
            "/nbs-contingent", params={"nbs_id": data["nbs_02"]}, headers=headers
        ).status_code
        == 403
    )


def test_get_by_id_is_limited(client, data, contingents):
    headers = betreiberstandort_headers("01")
    assert (
        client.get(
            f"/nbs-contingent/{contingents['n1b1']}", headers=headers
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/nbs-contingent/{contingents['n1b2']}", headers=headers
        ).status_code
        == 404
    )

    headers = multi_nbs_headers({"01": ["01"]})
    params = {"nbs_id": data["nbs_01"]}
    assert (
        client.get(
            f"/nbs-contingent/{contingents['n1b1']}", params=params, headers=headers
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/nbs-contingent/{contingents['n1b2']}", params=params, headers=headers
        ).status_code
        == 404
    )


def test_betreiberstandort_creates_and_updates(client, data, resources):
    headers = betreiberstandort_headers("01")
    response = client.post(
        "/nbs-contingent", json=body(data, resources), headers=headers
    )
    assert response.status_code == 200
    created = response.json()["nbs_contingent"]
    assert created["betreiberstandort_id"] == data["bs_01"]

    response = client.put(
        f"/nbs-contingent/{created['id']}",
        json=body(data, resources, value=75),
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["nbs_contingent"]["value"] == 75


def test_validation(client, data, resources):
    headers = betreiberstandort_headers("01")
    # NBS 02 is not assigned to Betreiberstandort 01
    assert (
        client.post(
            "/nbs-contingent", json=body(data, resources, nbs="02"), headers=headers
        ).status_code
        == 422
    )
    # resource of another Betreiberstandort
    assert (
        client.post(
            "/nbs-contingent",
            json=body(data, resources, resource_id=resources["02"]),
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/nbs-contingent", json=body(data, resources, value=0), headers=headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/nbs-contingent",
            json=body(data, resources, end_date="2026-01-01T00:00:00Z"),
            headers=headers,
        ).status_code
        == 422
    )


def test_write_access_is_limited(client, data, resources, contingents):
    payload = body(data, resources)
    nbs_headers = multi_nbs_headers({"01": ["01"]})
    assert (
        client.post("/nbs-contingent", json=payload, headers=nbs_headers).status_code
        == 403
    )
    assert (
        client.put(
            f"/nbs-contingent/{contingents['n1b1']}", json=payload, headers=nbs_headers
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/nbs-contingent/{contingents['n1b2']}",
            json=payload,
            headers=betreiberstandort_headers("01"),
        ).status_code
        == 404
    )
    assert client.get("/nbs-contingent").status_code == 401


def test_dates_are_normalized_to_utc(client, data, resources):
    response = client.post(
        "/nbs-contingent",
        json=body(
            data,
            resources,
            start_date="2027-01-01T02:00:00+02:00",
            end_date="2027-06-01T00:00:00Z",
        ),
        headers=betreiberstandort_headers("01"),
    )
    assert response.status_code == 200
    assert response.json()["nbs_contingent"]["start_date"] == "2027-01-01T00:00:00Z"


@pytest.mark.parametrize(
    "method, path", [("GET", "/nbs-contingent/0"), ("PUT", "/nbs-contingent/0")]
)
def test_non_positive_path_id_is_rejected(client, data, method, path):
    response = client.request(
        method,
        path,
        params={"nbs_id": data["nbs_01"]},
        headers=betreiberstandort_headers("01"),
        json={},
    )
    assert response.status_code == 422


def distribute(database_session, data, nbs_contingent_id):
    org = OrgUnit(name="A", short_code="A", nbs_id=data["nbs_01"])
    database_session.add(org)
    database_session.commit()
    database_session.add(
        Contingent(
            nbs_contingent_id=nbs_contingent_id,
            org_unit_id=org.id,
            start_date=datetime(2027, 3, 1, tzinfo=UTC),
            end_date=datetime(2027, 6, 1, tzinfo=UTC),
            relative_share=1,
        )
    )
    database_session.commit()


def test_distributed_nbs_contingent_may_only_be_extended(
    client, data, resources, contingents, database_session
):
    headers = betreiberstandort_headers("01")
    stored = client.get(f"/nbs-contingent/{contingents['n1b1']}", headers=headers)
    current = stored.json()["nbs_contingent"]
    base = body(
        data,
        resources,
        value=current["value"],
        start_date=current["start_date"],
        end_date=current["end_date"],
    )

    def put(**overrides):
        return client.put(
            f"/nbs-contingent/{contingents['n1b1']}",
            json={**base, **overrides},
            headers=headers,
        )

    # without any distribution everything can be changed
    assert put(value=base["value"] + 1).status_code == 200
    base["value"] += 1

    distribute(database_session, data, contingents["n1b1"])
    second = Resource(
        betreiberstandort_id=data["bs_01"],
        name="GPU",
        short_code="gpu",
        unit="h",
        unit_factor=1,
        type=ResourceType.CUMULATIVE,
    )
    database_session.add(second)
    database_session.commit()

    for rejected in (
        {"value": base["value"] + 1},
        {"nbs_id": data["nbs_02"]},
        {"resource_id": second.id},
        {"start_date": "2027-04-01T00:00:00Z"},
        {"end_date": "2027-05-01T00:00:00Z"},
    ):
        response = put(**rejected)
        assert response.status_code == 422, rejected
        assert isinstance(response.json()["detail"], str)

    assert (
        "End date must not be before"
        in put(end_date="2027-05-01T00:00:00Z").json()["detail"]
    )
    assert "already distributed" in put(value=base["value"] + 1).json()["detail"]

    # extending is fine
    response = put(start_date="2020-01-01T00:00:00Z", end_date="2099-01-01T00:00:00Z")
    assert response.status_code == 200
