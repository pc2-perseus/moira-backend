from moira.models import NBSToBetreiberStandort, OrgUnit, ResearchUnit
from tests.services.jwt.helper import create_jwt


def test_units_are_limited_to_granted_nbs(database_session, data, client):
    for nbs in ("nbs_01", "nbs_02"):
        org_unit = OrgUnit(name=f"O-{nbs}", short_code="O", nbs_id=data[nbs])
        database_session.add(org_unit)
        database_session.flush()
        research_unit = ResearchUnit(
            name=f"R-{nbs}", short_code="R", nbs_id=data[nbs], parent_id=org_unit.id
        )
        database_session.add(research_unit)
    database_session.commit()

    token = create_jwt(
        sub="test",
        name="Service",
        email="service@example.com",
        nbs_access={"01": ["01"]},
    )
    headers = {"Authorization": f"Bearer {token}"}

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
