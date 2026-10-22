import pytest
from fastapi.testclient import TestClient

from moira.features.api_keys.service import ApiKeyService
from moira.features.org_units.datamodel import OrgUnit
from moira.features.research_units.datamodel import ResearchUnit
from moira.features.security.jwt import COOKIE_JWT_NAME, create_jwt
from moira.internal.database import get_database_session
from moira.main import app


@pytest.fixture
def client(database_session, data):
    app.dependency_overrides[get_database_session] = lambda: database_session
    try:
        test_client = TestClient(app)
        test_client.params = {"nbs_id": data["nbs_01"]}
        yield test_client
    finally:
        app.dependency_overrides.pop(get_database_session, None)


@pytest.fixture
def user_headers():
    token = create_jwt(
        sub="user-id",
        name="Stella Siegen",
        email="stella@example.com",
        nbs_access={"01": ["01", "03"]},
    )
    return {"Cookie": f"{COOKIE_JWT_NAME}={token}"}


@pytest.fixture
def units(database_session, data):
    own = OrgUnit(name="Physics", short_code="PHYS", nbs_id=data["nbs_01"])
    other = OrgUnit(name="Other site", short_code="OTHER", nbs_id=data["nbs_02"])
    database_session.add_all([own, other])
    database_session.commit()
    ids = {"own": own.id, "other": other.id}
    research = ResearchUnit(
        name="Research", short_code="RES", nbs_id=data["nbs_01"], parent_id=own.id
    )
    other_research = ResearchUnit(
        name="Other research",
        short_code="OTHER",
        nbs_id=data["nbs_02"],
        parent_id=other.id,
    )
    database_session.add_all([research, other_research])
    database_session.commit()
    return {**ids, "research": research.id, "other_research": other_research.id}


def test_workspace_responses_wrap_scoped_resources(client, data, units, user_headers):
    response = client.get("/nbs", headers=user_headers)
    assert response.status_code == 200
    assert response.json() == {
        "nbs": [
            {
                "id": data["nbs_01"],
                "name": "01",
                "short_code": "01",
                "id_for_cid": "01",
                "org_units": [
                    {
                        "id": units["own"],
                        "name": "Physics",
                        "short_code": "PHYS",
                        "nbs_id": data["nbs_01"],
                        "org_units": [],
                        "research_units": [
                            {
                                "id": units["research"],
                                "name": "Research",
                                "short_code": "RES",
                                "nbs_id": data["nbs_01"],
                            }
                        ],
                    }
                ],
                "betreiberstandorte": [
                    {
                        "id": data["bs_01"],
                        "name": "01",
                        "short_code": "01",
                        "id_for_cid": "01",
                    }
                ],
            }
        ]
    }

    for path, key, expected_id in [
        ("/org-unit", "org-units", units["own"]),
        ("/research-unit", "research-units", units["research"]),
        (
            f"/org-unit/{units['own']}/research-units",
            "research-units",
            units["research"],
        ),
    ]:
        response = client.get(path, headers=user_headers)
        assert response.status_code == 200
        assert set(response.json()) == {key}
        assert [entry["id"] for entry in response.json()[key]] == [expected_id]


@pytest.mark.parametrize(
    "path,resource", [("/org-unit", "org-units"), ("/research-unit", "research-units")]
)
def test_empty_lists_still_return_objects(client, data, user_headers, path, resource):
    response = client.get(path, headers=user_headers)
    assert response.status_code == 200
    assert response.json() == {resource: []}


@pytest.mark.parametrize(
    "path,key",
    [
        ("/org-unit", "org-unit"),
        ("/research-unit", "research-unit"),
    ],
)
def test_create_and_update_return_saved_records(
    client, database_session, data, units, user_headers, path, key
):
    body = {"name": "New unit", "short_code": "NEW", "parent_id": units["own"]}
    response = client.post(path, headers=user_headers, json=body)
    assert response.status_code == 200
    assert set(response.json()) == {key}
    record = response.json()[key]
    assert isinstance(record["id"], int)
    children = {"org_units": [], "research_units": []} if key == "org-unit" else {}
    assert record == {
        "name": body["name"],
        "short_code": body["short_code"],
        "id": record["id"],
        "nbs_id": data["nbs_01"],
        **children,
    }
    model = OrgUnit if key == "org-unit" else ResearchUnit
    assert database_session.get(model, record["id"]).parent_id == units["own"]

    parent_id = None if key == "org-unit" else units["own"]
    body = {"name": "Updated unit", "short_code": "UPDATED", "parent_id": parent_id}
    response = client.put(f"{path}/{record['id']}", headers=user_headers, json=body)
    assert response.status_code == 200
    assert response.json() == {
        key: {
            "name": body["name"],
            "short_code": body["short_code"],
            "id": record["id"],
            "nbs_id": data["nbs_01"],
            **children,
        }
    }
    assert database_session.get(model, record["id"]).parent_id == parent_id


@pytest.mark.parametrize(
    "path,key",
    [
        ("/org-unit", "other"),
        ("/research-unit", "other_research"),
    ],
)
def test_mutations_reject_other_sites_and_missing_records(
    client, data, units, user_headers, path, key
):
    body = {"name": "Updated", "short_code": "UP", "parent_id": units["own"]}
    for record_id in [units[key], 9999]:
        response = client.put(f"{path}/{record_id}", headers=user_headers, json=body)
        assert response.status_code == 404
        assert isinstance(response.json()["detail"], str)

    response = client.post(
        path, headers=user_headers, json={**body, "parent_id": units["other"]}
    )
    assert response.status_code == 404
    response = client.post(path, headers=user_headers, json={})
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_nested_research_rejects_other_site_and_missing_org(
    client, data, units, user_headers
):
    for record_id in [units["other"], 9999]:
        response = client.get(
            f"/org-unit/{record_id}/research-units", headers=user_headers
        )
        assert response.status_code == 404
        assert response.json() == {"detail": "Org unit not found"}


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/nbs"),
        ("get", "/org-unit"),
        ("get", "/research-unit"),
        ("get", "/org-unit/1/research-units"),
        ("post", "/org-unit"),
        ("post", "/research-unit"),
        ("put", "/org-unit/1"),
        ("put", "/research-unit/1"),
    ],
)
def test_workspace_routes_require_session(client, method, path):
    response = client.request(method, path, json={"name": "Unit", "short_code": "U"})
    assert response.status_code == 401
    assert isinstance(response.json(), dict)


def test_admin_routes_require_api_key_and_respect_provider_scope(
    client, database_session, data, user_headers
):
    key = ApiKeyService(database_session).create_api_key("test", data["bs_01"])
    headers = {"X-API-Key": key.plain_key}
    response = client.get("/admin/nbs", headers=headers)
    assert response.status_code == 200
    assert set(response.json()) == {"nbs"}
    assert [nbs["id"] for nbs in response.json()["nbs"]] == [data["nbs_01"]]

    response = client.get(f"/admin/nbs/{data['nbs_01']}", headers=headers)
    assert response.status_code == 200
    assert response.json()["nbs"]["id"] == data["nbs_01"]
    for record_id in [data["nbs_02"], 9999]:
        response = client.get(f"/admin/nbs/{record_id}", headers=headers)
        assert response.status_code == 404

    for path in ["/admin/nbs", f"/admin/nbs/{data['nbs_01']}"]:
        for rejected_headers in [{}, user_headers, {"X-API-Key": "invalid"}]:
            assert client.get(path, headers=rejected_headers).status_code == 401
    assert client.get("/nbs", headers=headers).status_code == 401


def test_old_routes_are_removed(client, data, user_headers):
    assert client.get("/betreiberstandorte", headers=user_headers).status_code == 404
    for path in [
        "/frontend/org_data/nbs",
        "/api/org_data/nbs",
        "/org_data/nbs",
        "/org-unit/org_units",
        "/org-unit/nbs",
        "/org-unit/betreiberstandorte",
        "/org-unit/org-units",
        "/org-unit/research-units",
        "/org-unit/org-units/research-units",
        "/admin/org-unit/nbs",
    ]:
        # Old URLs can match a new parameterized route but fail ID validation.
        assert client.get(path, headers=user_headers).status_code in (404, 405, 422)


def test_openapi_exposes_object_responses_and_only_new_paths(client):
    schema = client.get("/openapi.json").json()
    assert "/betreiberstandorte" not in schema["paths"]
    assert "BetreiberstandorteResponse" not in schema["components"]["schemas"]
    resource_tags = {
        "/nbs": "NBS",
        "/admin/nbs": "NBS",
        "/org-unit": "Org Unit",
        "/research-unit": "Research Unit",
    }
    for path, operations in schema["paths"].items():
        assert "_" not in path
        assert not path.startswith(("/frontend", "/api/"))
        assert not path.startswith(("/org-unit/org-units", "/admin/org-unit"))
        for prefix, tag in resource_tags.items():
            if path == prefix or path.startswith(f"{prefix}/"):
                assert all(
                    operation["tags"] == [tag] for operation in operations.values()
                )
        for operation in operations.values():
            response = (
                operation["responses"]
                .get("200", {})
                .get("content", {})
                .get("application/json")
            )
            if response is None:
                continue
            model = response["schema"]
            if "$ref" in model:
                model = schema["components"]["schemas"][model["$ref"].rsplit("/", 1)[1]]
            assert model["type"] == "object"

    for path, method, key in [
        ("/org-unit", "get", "org-units"),
        ("/org-unit", "post", "org-unit"),
        ("/org-unit/{id}", "put", "org-unit"),
        ("/research-unit", "get", "research-units"),
        ("/org-unit/{id}/research-units", "get", "research-units"),
        ("/research-unit", "post", "research-unit"),
        ("/research-unit/{id}", "put", "research-unit"),
        ("/nbs", "get", "nbs"),
        ("/admin/nbs", "get", "nbs"),
        ("/admin/nbs/{id}", "get", "nbs"),
        ("/security/me", "get", "user"),
    ]:
        response = schema["paths"][path][method]["responses"]["200"]["content"][
            "application/json"
        ]["schema"]
        model = schema["components"]["schemas"][response["$ref"].rsplit("/", 1)[1]]
        assert model["required"] == [key]
        assert set(model["properties"]) == {key}
