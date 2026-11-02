import pytest

from moira.models import Resource
from moira.models.resource import ResourceType
from tests.services.jwt.helper import create_jwt, multi_nbs_headers


def betreiberstandort_headers(code: str) -> dict[str, str]:
    token = create_jwt(
        sub=f"bs-{code}",
        name="Betreiberstandort",
        email="bs@example.com",
        nbs_access={},
        betreiberstandort=code,
    )
    return {"Authorization": f"Bearer {token}"}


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
    ids = {}
    for code, entry in entries.items():
        assert entry.id is not None
        ids[code] = entry.id
    return ids


def names(response) -> list[str]:
    return [resource["name"] for resource in response.json()["resources"]]


def test_betreiberstandort_lists_only_own_resources(client, data, resources):
    response = client.get("/resource", headers=betreiberstandort_headers("01"))
    assert response.status_code == 200
    assert names(response) == ["R-01"]


def test_nbs_lists_resources_of_assigned_betreiberstandorte(client, data, resources):
    response = client.get(
        "/resource",
        params={"nbs_id": data["nbs_01"]},
        headers=multi_nbs_headers({"01": ["01", "02", "03"]}),
    )
    assert response.status_code == 200
    assert names(response) == ["R-01", "R-02"]


def test_nbs_needs_nbs_id_and_access(client, data, resources):
    headers = multi_nbs_headers({"01": ["01", "02"]})
    assert client.get("/resource", headers=headers).status_code == 422
    assert (
        client.get(
            "/resource", params={"nbs_id": data["nbs_02"]}, headers=headers
        ).status_code
        == 403
    )


def test_get_by_id_is_limited_to_allowed_betreiberstandorte(client, data, resources):
    headers = betreiberstandort_headers("01")
    assert (
        client.get(f"/resource/{resources['01']}", headers=headers).status_code == 200
    )
    assert (
        client.get(f"/resource/{resources['02']}", headers=headers).status_code == 404
    )

    headers = multi_nbs_headers({"01": ["01", "03"]})
    params = {"nbs_id": data["nbs_01"]}
    assert (
        client.get(
            f"/resource/{resources['01']}", params=params, headers=headers
        ).status_code
        == 200
    )
    # 02 is linked to the NBS but not granted, 03 is granted but not linked
    for code in ("02", "03"):
        assert (
            client.get(
                f"/resource/{resources[code]}", params=params, headers=headers
            ).status_code
            == 404
        )


def test_betreiberstandort_creates_and_updates_own_resource(client, data, resources):
    headers = betreiberstandort_headers("01")
    body = {
        "name": "GPU",
        "short_code": "gpu",
        "unit": "h",
        "unit_factor": 3600,
        "type": "cumulative",
    }
    response = client.post("/resource", json=body, headers=headers)
    assert response.status_code == 200
    created = response.json()["resource"]
    assert created["betreiberstandort_id"] == data["bs_01"]

    response = client.put(
        f"/resource/{created['id']}",
        json={**body, "name": "GPU hours"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["resource"]["name"] == "GPU hours"

    # short code must be unique per Betreiberstandort, but may repeat elsewhere
    assert client.post("/resource", json=body, headers=headers).status_code == 422
    assert (
        client.post(
            "/resource", json=body, headers=betreiberstandort_headers("02")
        ).status_code
        == 200
    )


def test_write_access_is_limited(client, data, resources):
    body = {
        "name": "X",
        "short_code": "x",
        "unit": "h",
        "unit_factor": 1,
        "type": "snapshot",
    }
    nbs_headers = multi_nbs_headers({"01": ["01"]})
    assert client.post("/resource", json=body, headers=nbs_headers).status_code == 403
    assert (
        client.put(
            f"/resource/{resources['01']}", json=body, headers=nbs_headers
        ).status_code
        == 403
    )
    # a Betreiberstandort cannot change the resource of another one
    assert (
        client.put(
            f"/resource/{resources['02']}",
            json=body,
            headers=betreiberstandort_headers("01"),
        ).status_code
        == 404
    )
    assert client.get("/resource").status_code == 401


@pytest.mark.parametrize(
    "method, path", [("GET", "/resource/0"), ("PUT", "/resource/0")]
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


@pytest.mark.parametrize(
    "overrides",
    [
        {"name": ""},
        {"name": "   "},
        {"short_code": ""},
        {"unit": ""},
        {"name": "x" * 256},
        {"short_code": "x" * 65},
        {"unit": "x" * 65},
    ],
)
def test_create_rejects_invalid_text_fields(client, overrides):
    body = {
        "name": "GPU",
        "short_code": "gpu",
        "unit": "h",
        "unit_factor": 1,
        "type": "cumulative",
        **overrides,
    }
    response = client.post(
        "/resource", json=body, headers=betreiberstandort_headers("01")
    )
    assert response.status_code == 422
