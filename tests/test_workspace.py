import pytest
from fastapi.testclient import TestClient

from moira.features.org_units.datamodel import OrgUnit
from moira.features.research_units.datamodel import ResearchUnit
from moira.features.security.jwt import COOKIE_JWT_NAME, create_jwt
from moira.internal.database import get_database_session
from moira.main import app


@pytest.fixture
def workspace_client(database_session):
    app.dependency_overrides[get_database_session] = lambda: database_session
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_database_session, None)


def test_workspace_research_units_are_scoped_across_organizations(
    database_session, data, workspace_client
):
    org = OrgUnit(name="Physics", short_code="PHYS", nbs_id=data["nbs_01"])
    biology = OrgUnit(name="Biology", short_code="BIO", nbs_id=data["nbs_01"])
    other = OrgUnit(name="Other site", short_code="OTHER", nbs_id=data["nbs_02"])
    database_session.add_all([org, biology, other])
    database_session.commit()
    database_session.add_all(
        [
            ResearchUnit(
                name="Nested research",
                short_code="NEST",
                nbs_id=data["nbs_01"],
                parent_id=org.id,
            ),
            ResearchUnit(
                name="Biology research",
                short_code="BIO",
                nbs_id=data["nbs_01"],
                parent_id=biology.id,
            ),
            ResearchUnit(
                name="Other site",
                short_code="OTHER",
                nbs_id=data["nbs_02"],
                parent_id=other.id,
            ),
        ]
    )
    database_session.commit()

    token = create_jwt(
        sub="user-id",
        name="Stella Siegen",
        email="stella@example.com",
        nbs_access={"01": ["01"]},
    )
    response = workspace_client.get(
        "/research-unit",
        params={"nbs_id": data["nbs_01"]},
        headers={"Cookie": f"{COOKIE_JWT_NAME}={token}"},
    )

    assert response.status_code == 200
    assert {unit["name"] for unit in response.json()["research-units"]} == {
        "Nested research",
        "Biology research",
    }


def test_workspace_research_units_require_login(workspace_client):
    assert workspace_client.get("/research-unit").status_code == 401
