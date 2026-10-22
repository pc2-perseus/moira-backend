from unittest.mock import Mock

import jwt
import pytest
from fastapi.testclient import TestClient

from moira.features.nbs.datamodel import NBS
from moira.features.org_units.datamodel import OrgUnit
from moira.features.research_units.datamodel import ResearchUnit
from moira.features.security.jwt import (
    COOKIE_JWT_NAME,
    create_jwt,
    decode_jwt,
    renew_jwt,
)
from moira.features.security.router import (
    COOKIE_OIDC_NAME,
    generate_keycloak_service,
    signer,
)
from moira.internal.database import get_database_session
from moira.internal.links import NBSToBetreiberStandort
from moira.internal.settings import Settings
from moira.main import app


def headers(access):
    token = create_jwt(
        sub="multi-user", name="Multi NBS", email="multi@example.com", nbs_access=access
    )
    return {"Cookie": f"{COOKIE_JWT_NAME}={token}"}


@pytest.fixture
def client(database_session):
    app.dependency_overrides[get_database_session] = lambda: database_session
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_database_session, None)


def test_login_retains_all_staff_nbs_and_provider_pairings(client):
    def entitlement(provider, nbs, role="10000043-3"):
        return f"urn:geant:dfn.de:idm.nrw:test:contextrole:rid={role}:rname=staff:cid={provider}-{nbs}-000000:cname=Test"

    keycloak = Mock()
    keycloak.get_token.return_value = {"id_token": "test-token"}
    keycloak.get_decoded_claims.return_value = {
        "sub": "multi-user",
        "given_name": "Multi",
        "family_name": "NBS",
        "email": "multi@example.com",
        "eduperson_entitlement": [
            entitlement("02", "01"),
            entitlement("03", "02"),
            entitlement("02", "01"),
            entitlement("01", "03", "10000043-1"),
            "unrelated",
        ],
    }
    app.dependency_overrides[generate_keycloak_service] = lambda: keycloak
    try:
        response = client.get(
            "/security/callback",
            params={"state": "state", "code": "code"},
            headers={
                "Cookie": f"{COOKIE_OIDC_NAME}={signer.dumps({'state': 'state', 'nonce': 'nonce', 'code_verifier': 'verifier'})}"
            },
            follow_redirects=False,
        )
        assert response.status_code == 307
        token = response.cookies[COOKIE_JWT_NAME]
        assert decode_jwt(token).nbs_access == {"01": ["02"], "02": ["03"]}
        me = client.get(
            "/security/me", headers={"Cookie": f"{COOKIE_JWT_NAME}={token}"}
        )
        assert me.json()["user"]["nbs_access"] == {"01": ["02"], "02": ["03"]}
    finally:
        app.dependency_overrides.pop(generate_keycloak_service, None)


def test_nbs_list_is_sorted_and_filters_unknown_grants(client, database_session, data):
    database_session.get(NBS, data["nbs_01"]).name = "Z Site"
    database_session.get(NBS, data["nbs_02"]).name = "A Site"
    database_session.commit()
    response = client.get(
        "/nbs", headers=headers({"01": ["02"], "02": ["03"], "99": ["01"]})
    )
    assert response.status_code == 200
    assert [site["id"] for site in response.json()["nbs"]] == [
        data["nbs_02"],
        data["nbs_01"],
    ]
    assert (
        client.get("/nbs", headers=headers({"01": []})).json()["nbs"][0]["id"]
        == data["nbs_01"]
    )
    assert client.get("/nbs", headers=headers({"99": ["01"]})).json() == {"nbs": []}
    assert client.get("/nbs", headers=headers({})).json() == {"nbs": []}


@pytest.mark.parametrize(
    "code,grants,providers",
    [
        ("01", ["01", "02"], ["01", "02"]),
        ("01", ["01", "03"], ["01"]),
        ("01", ["01", "99"], ["01"]),
        ("01", [], []),
        ("02", ["01", "02", "03"], ["03"]),
    ],
)
def test_embedded_providers_intersect_grants_with_site_links(
    client, data, code, grants, providers
):
    response = client.get("/nbs", headers=headers({code: grants}))
    assert response.status_code == 200
    sites = response.json()["nbs"]
    assert len(sites) == 1
    assert sites[0]["id"] == data[f"nbs_{code}"]
    assert [provider["id"] for provider in sites[0]["betreiberstandorte"]] == [
        data[f"bs_{provider}"] for provider in providers
    ]


def test_selected_nbs_isolates_data_providers_and_mutations(
    client, database_session, data
):
    # Both NBS may use provider 02, but this user only has that grant for NBS 01.
    database_session.add(
        NBSToBetreiberStandort(
            nbs_id=data["nbs_02"], betreiberstandort_id=data["bs_02"]
        )
    )
    own = OrgUnit(name="First org", short_code="FIRST", nbs_id=data["nbs_01"])
    second = OrgUnit(name="Second org", short_code="SECOND", nbs_id=data["nbs_02"])
    database_session.add_all([own, second])
    database_session.commit()
    own_id, second_id = own.id, second.id
    database_session.add_all(
        [
            ResearchUnit(
                name="First research",
                short_code="FIRST",
                nbs_id=data["nbs_01"],
                parent_id=own_id,
            ),
            ResearchUnit(
                name="Second research",
                short_code="SECOND",
                nbs_id=data["nbs_02"],
                parent_id=second_id,
            ),
        ]
    )
    database_session.commit()
    auth = headers({"01": ["02"], "02": ["03"]})
    sites = {
        site["id_for_cid"]: site
        for site in client.get("/nbs", headers=auth).json()["nbs"]
    }
    for code, provider in [("01", "02"), ("02", "03")]:
        params = {"nbs_id": data[f"nbs_{code}"]}
        assert [item["id"] for item in sites[code]["betreiberstandorte"]] == [
            data[f"bs_{provider}"]
        ]
        for path, key in [
            ("/org-unit", "org-units"),
            ("/research-unit", "research-units"),
        ]:
            response = client.get(path, params=params, headers=auth)
            assert response.status_code == 200
            assert {item["nbs_id"] for item in response.json()[key]} == {
                data[f"nbs_{code}"]
            }

    params = {"nbs_id": data["nbs_02"]}
    body = {"name": "New", "short_code": "NEW", "parent_id": second_id}
    for path, key in [("/org-unit", "org-unit"), ("/research-unit", "research-unit")]:
        response = client.post(path, headers=auth, params=params, json=body)
        assert response.status_code == 200
        record = response.json()[key]
        assert record["nbs_id"] == data["nbs_02"]
        response = client.put(
            f"{path}/{record['id']}",
            headers=auth,
            params=params,
            json={**body, "name": "Updated"},
        )
        assert response.json()[key]["name"] == "Updated"
        assert (
            client.post(
                path, headers=auth, params=params, json={**body, "parent_id": own_id}
            ).status_code
            == 404
        )
    assert (
        client.put(
            f"/org-unit/{own_id}", headers=auth, params=params, json=body
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/org-unit/{own_id}/research-units", headers=auth, params=params
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/org-unit/{second_id}/research-units", headers=auth, params=params
        ).status_code
        == 200
    )


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/org-unit"),
        ("get", "/research-unit"),
        ("get", "/org-unit/1/research-units"),
        ("post", "/org-unit"),
        ("post", "/research-unit"),
        ("put", "/org-unit/1"),
        ("put", "/research-unit/1"),
    ],
)
def test_scoped_routes_require_a_valid_granted_nbs(client, data, method, path):
    auth = headers({"01": ["01"]})
    body = {"name": "Unit", "short_code": "U"}
    assert client.request(method, path, headers=auth, json=body).status_code == 422
    for nbs_id in ["invalid", -1]:
        assert (
            client.request(
                method, path, headers=auth, json=body, params={"nbs_id": nbs_id}
            ).status_code
            == 422
        )
    for nbs_id in [data["nbs_02"], 9999]:
        response = client.request(
            method, path, headers=auth, json=body, params={"nbs_id": nbs_id}
        )
        assert response.status_code == 403
        assert response.json() == {"detail": "NBS not allowed"}


def test_legacy_session_requires_login_and_multi_grants_survive_renewal(client):
    from datetime import UTC, datetime, timedelta

    now = datetime.now(UTC).replace(microsecond=0)
    access = {"01": ["02"], "02": ["03"]}
    token = create_jwt(
        sub="multi",
        name="Multi",
        email="multi@example.com",
        nbs_access=access,
        now=now - timedelta(seconds=Settings().jwt_lifetime_seconds // 2 + 10),
    )
    payload = decode_jwt(token)
    renewed = decode_jwt(renew_jwt(payload, now=now))
    assert renewed.nbs_access == access
    assert renewed.auth_time == payload.auth_time
    legacy = payload.model_dump(exclude={"nbs_access"}) | {
        "nbs": "01",
        "betreiberstandort": ["02"],
    }
    old_token = jwt.encode(legacy, Settings().jwt_secret_key, algorithm="HS256")
    for path in ["/security/me", "/nbs"]:
        assert (
            client.get(
                path, headers={"Cookie": f"{COOKIE_JWT_NAME}={old_token}"}
            ).status_code
            == 401
        )
