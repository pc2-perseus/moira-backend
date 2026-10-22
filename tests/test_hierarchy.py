import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from moira.features.api_keys.service import ApiKeyService
from moira.features.betreiberstandorte.datamodel import BetreiberStandort
from moira.features.org_units.datamodel import OrgUnit
from moira.features.research_units.datamodel import ResearchUnit
from moira.features.security.jwt import COOKIE_JWT_NAME, create_jwt
from moira.internal.database import get_database_session
from moira.internal.links import NBSToBetreiberStandort
from moira.main import app


@pytest.fixture
def client(database_session):
    app.dependency_overrides[get_database_session] = lambda: database_session
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_database_session, None)


def auth(access):
    token = create_jwt(
        sub="tree-user", name="Tree User", email="tree@example.com", nbs_access=access
    )
    return {"Cookie": f"{COOKIE_JWT_NAME}={token}"}


@pytest.fixture
def hierarchy(database_session, data):
    records = {}
    for key, name, parent, nbs in [
        ("z", "Zulu", None, "01"),
        ("a", "Alpha", None, "01"),
        ("child", "Child", "a", "01"),
        ("deep", "Deep", "child", "01"),
        ("other", "Other site", None, "02"),
    ]:
        org = OrgUnit(
            name=name,
            short_code=key,
            nbs_id=data[f"nbs_{nbs}"],
            parent_id=records.get(parent),
        )
        database_session.add(org)
        database_session.commit()
        records[key] = org.id
    for key, parent, nbs in [
        ("z-root", "z", "01"),
        ("a-root", "z", "01"),
        ("nested", "deep", "01"),
        ("other-research", "other", "02"),
    ]:
        research = ResearchUnit(
            name=key,
            short_code=key,
            nbs_id=data[f"nbs_{nbs}"],
            parent_id=records.get(parent),
        )
        database_session.add(research)
        database_session.commit()
        records[key] = research.id
    return records


def walk(record):
    yield record
    for child in [*record.get("org_units", []), *record.get("research_units", [])]:
        yield from walk(child)


def test_nbs_returns_complete_ordered_scoped_tree(client, data, hierarchy):
    response = client.get("/nbs", headers=auth({"01": ["01"]}))
    assert response.status_code == 200
    (site,) = response.json()["nbs"]
    assert site["id"] == data["nbs_01"]
    assert [org["id"] for org in site["org_units"]] == [hierarchy["a"], hierarchy["z"]]
    assert "research_units" not in site
    assert [provider["id"] for provider in site["betreiberstandorte"]] == [
        data["bs_01"]
    ]
    assert [unit["id"] for unit in site["org_units"][1]["research_units"]] == [
        hierarchy["a-root"],
        hierarchy["z-root"],
    ]
    (child,) = site["org_units"][0]["org_units"]
    assert child["id"] == hierarchy["child"]
    (deep,) = child["org_units"]
    assert deep["id"] == hierarchy["deep"]
    assert deep["org_units"] == []
    assert [unit["id"] for unit in deep["research_units"]] == [hierarchy["nested"]]
    entries = list(walk(site))
    assert len(entries) == 8
    assert all("parent_id" not in entry for entry in entries)
    assert all(entry["nbs_id"] == data["nbs_01"] for entry in entries[1:])
    assert len(
        {(entry.get("nbs_id"), entry["short_code"]) for entry in entries}
    ) == len(entries)


def test_admin_uses_the_same_trees_and_keeps_provider_scope(
    client, database_session, data, hierarchy
):
    key = ApiKeyService(database_session).create_api_key("tree", data["bs_01"])
    user_tree = client.get("/nbs", headers=auth({"01": ["01"]})).json()["nbs"]
    headers = {"X-API-Key": key.plain_key}
    assert client.get("/admin/nbs", headers=headers).json() == {"nbs": user_tree}
    assert client.get(f"/admin/nbs/{data['nbs_01']}", headers=headers).json() == {
        "nbs": user_tree[0]
    }
    assert (
        client.get(f"/admin/nbs/{data['nbs_02']}", headers=headers).status_code == 404
    )
    both = client.get("/nbs", headers=auth({"01": [], "02": []})).json()["nbs"]
    assert len(both) == 2
    assert [unit["id"] for unit in both[1]["org_units"]] == [hierarchy["other"]]
    assert all(unit["nbs_id"] == data["nbs_02"] for unit in list(walk(both[1]))[1:])


def test_org_list_and_mutations_return_subtrees_without_parent_ids(
    client, database_session, data, hierarchy
):
    headers = auth({"01": []})
    params = {"nbs_id": data["nbs_01"]}
    site = client.get("/nbs", headers=headers).json()["nbs"][0]
    assert client.get("/org-unit", headers=headers, params=params).json() == {
        "org-units": site["org_units"]
    }
    response = client.put(
        f"/org-unit/{hierarchy['a']}",
        headers=headers,
        params=params,
        json={"name": "Renamed", "short_code": "A", "parent_id": hierarchy["z"]},
    )
    assert response.status_code == 200
    saved = response.json()["org-unit"]
    assert saved["name"] == "Renamed"
    assert (
        saved["org_units"][0]["org_units"][0]["research_units"][0]["id"]
        == hierarchy["nested"]
    )
    assert "parent_id" not in saved
    assert database_session.get(OrgUnit, hierarchy["a"]).parent_id == hierarchy["z"]
    response = client.post(
        "/org-unit",
        headers=headers,
        params=params,
        json={"name": "New", "short_code": "NEW", "parent_id": hierarchy["deep"]},
    )
    assert response.status_code == 200
    created = response.json()["org-unit"]
    assert created["org_units"] == created["research_units"] == []
    assert "parent_id" not in created
    assert database_session.get(OrgUnit, created["id"]).parent_id == hierarchy["deep"]
    leaves = client.get("/research-unit", headers=headers, params=params).json()[
        "research-units"
    ]
    assert len(leaves) == 3
    assert all("parent_id" not in leaf and "org_units" not in leaf for leaf in leaves)
    direct = client.get(
        f"/org-unit/{hierarchy['a']}/research-units", headers=headers, params=params
    ).json()
    assert direct == {"research-units": []}


@pytest.mark.parametrize("parent", ["a", "child", "deep"])
def test_updates_reject_self_and_descendant_cycles(
    client, database_session, data, hierarchy, parent
):
    response = client.put(
        f"/org-unit/{hierarchy['a']}",
        headers=auth({"01": []}),
        params={"nbs_id": data["nbs_01"]},
        json={"name": "Alpha", "short_code": "a", "parent_id": hierarchy[parent]},
    )
    assert response.status_code == 400
    assert database_session.get(OrgUnit, hierarchy["a"]).parent_id is None


def test_legacy_cycles_orphans_and_cross_site_links_are_rooted_without_duplicates(
    client, database_session, data, hierarchy
):
    first = database_session.get(OrgUnit, hierarchy["a"])
    first.parent_id = hierarchy["deep"]
    orphan = OrgUnit(
        name="Orphan", short_code="ORPH", nbs_id=data["nbs_01"], parent_id=99999
    )
    cross = OrgUnit(
        name="Cross",
        short_code="CROSS",
        nbs_id=data["nbs_02"],
        parent_id=hierarchy["z"],
    )
    database_session.add_all([first, orphan, cross])
    database_session.commit()
    sites = client.get("/nbs", headers=auth({"01": [], "02": []})).json()["nbs"]
    assert {org["id"] for org in sites[0]["org_units"]} == {
        hierarchy["a"],
        hierarchy["child"],
        hierarchy["deep"],
        hierarchy["z"],
        orphan.id,
    }
    assert cross.id in {org["id"] for org in sites[1]["org_units"]}
    assert all("research_units" not in site for site in sites)
    for site in sites:
        entries = list(walk(site))[1:]
        assert all(entry["nbs_id"] == site["id"] for entry in entries)
        assert len({("org_units" in entry, entry["id"]) for entry in entries}) == len(
            entries
        )
    response = client.get(
        f"/org-unit/{hierarchy['z']}/research-units",
        headers=auth({"01": []}),
        params={"nbs_id": data["nbs_01"]},
    )
    assert {unit["id"] for unit in response.json()["research-units"]} == {
        hierarchy["z-root"],
        hierarchy["a-root"],
    }


def test_tree_uses_bulk_queries_without_loading_relationships(
    client, database_session, hierarchy
):
    queries = []

    def record(connection, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            queries.append(statement)

    engine = database_session.get_bind()
    event.listen(engine, "before_cursor_execute", record)
    try:
        response = client.get("/nbs", headers=auth({"01": [], "02": []}))
        assert response.status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", record)
    assert len(queries) == 4


def test_read_schema_omits_parent_but_write_schema_keeps_it(client):
    models = client.get("/openapi.json").json()["components"]["schemas"]
    assert {"org_units", "betreiberstandorte"} <= set(models["NBSRead"]["required"])
    assert "research_units" not in models["NBSRead"]["properties"]
    assert {"org_units", "research_units"} <= set(models["OrgUnitRead"]["required"])
    assert "parent_id" in models["ResearchUnitRequestModel"]["required"]
    for name in ["OrgUnitRead", "ResearchUnitRead"]:
        assert "parent_id" not in models[name]["properties"]
        assert "nbs_id" in models[name]["properties"]
    for name in ["OrgUnitRequestModel", "ResearchUnitRequestModel"]:
        assert "parent_id" in models[name]["properties"]


def test_embedded_providers_intersect_each_sites_links_and_grants(
    client, database_session, data
):
    database_session.add(
        NBSToBetreiberStandort(
            nbs_id=data["nbs_02"], betreiberstandort_id=data["bs_02"]
        )
    )
    database_session.get(BetreiberStandort, data["bs_01"]).name = "Zulu"
    database_session.get(BetreiberStandort, data["bs_02"]).name = "Alpha"
    database_session.commit()
    response = client.get(
        "/nbs", headers=auth({"01": ["01", "02", "03", "99"], "02": ["03"]})
    )
    assert response.status_code == 200
    sites = response.json()["nbs"]
    assert [provider["id"] for provider in sites[0]["betreiberstandorte"]] == [
        data["bs_02"],
        data["bs_01"],
    ]
    assert [provider["id"] for provider in sites[1]["betreiberstandorte"]] == [
        data["bs_03"]
    ]
    assert (
        client.get("/nbs", headers=auth({"01": []})).json()["nbs"][0][
            "betreiberstandorte"
        ]
        == []
    )
    key = ApiKeyService(database_session).create_api_key("shared", data["bs_02"])
    headers = {"X-API-Key": key.plain_key}
    admin_sites = client.get("/admin/nbs", headers=headers).json()["nbs"]
    assert len(admin_sites) == 2
    for site in admin_sites:
        assert [provider["id"] for provider in site["betreiberstandorte"]] == [
            data["bs_02"]
        ]
        assert (
            client.get(f"/admin/nbs/{site['id']}", headers=headers).json()["nbs"]
            == site
        )


@pytest.mark.parametrize("parent", ["missing", None])
@pytest.mark.parametrize("method", ["post", "put"])
def test_research_writes_require_parent(client, data, hierarchy, method, parent):
    body = {"name": "Research", "short_code": "R"}
    if parent != "missing":
        body["parent_id"] = parent
    path = (
        "/research-unit"
        if method == "post"
        else f"/research-unit/{hierarchy['nested']}"
    )
    response = client.request(
        method,
        path,
        headers=auth({"01": []}),
        params={"nbs_id": data["nbs_01"]},
        json=body,
    )
    assert response.status_code == 422


@pytest.mark.parametrize("method", ["post", "put"])
def test_research_rejects_invalid_parent(client, data, hierarchy, method):
    path = (
        "/research-unit"
        if method == "post"
        else f"/research-unit/{hierarchy['nested']}"
    )
    for parent_id in [99999, hierarchy["other"]]:
        response = client.request(
            method,
            path,
            headers=auth({"01": []}),
            params={"nbs_id": data["nbs_01"]},
            json={"name": "Research", "short_code": "R", "parent_id": parent_id},
        )
        assert response.status_code == 404
