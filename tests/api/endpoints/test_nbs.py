import pytest
from sqlmodel import select

from moira.models import NBS
from tests.services.jwt.helper import create_jwt, multi_nbs_headers


@pytest.fixture
def headers():
    return multi_nbs_headers({"01": ["01"]})


def url(data, code="01"):
    return f"/nbs/{data[f'nbs_{code}']}/authorised-project-id"


def test_set_change_and_clear_authorised_project_id(
    client, database_session, data, headers
):
    response = client.put(
        url(data), headers=headers, json={"authorised_project_id": " 000001 "}
    )
    assert response.status_code == 200
    assert response.json()["nbs"]["id"] == data["nbs_01"]
    assert response.json()["nbs"]["authorised_project_id"] == "000001"

    listed = client.get("/nbs", headers=headers).json()["nbs"]
    assert [nbs["authorised_project_id"] for nbs in listed] == ["000001"]

    response = client.put(
        url(data), headers=headers, json={"authorised_project_id": "000002"}
    )
    assert response.json()["nbs"]["authorised_project_id"] == "000002"

    response = client.put(
        url(data), headers=headers, json={"authorised_project_id": None}
    )
    assert response.status_code == 200
    assert response.json()["nbs"]["authorised_project_id"] is None


def test_only_the_project_id_is_changed(client, database_session, data, headers):
    before = database_session.get(NBS, data["nbs_01"])
    name, short_code, id_for_cid = before.name, before.short_code, before.id_for_cid

    client.put(url(data), headers=headers, json={"authorised_project_id": "000001"})

    database_session.expire_all()
    after = database_session.exec(select(NBS).where(NBS.id == data["nbs_01"])).one()
    assert (after.name, after.short_code, after.id_for_cid) == (
        name,
        short_code,
        id_for_cid,
    )
    other = database_session.get(NBS, data["nbs_02"])
    assert other.authorised_project_id is None


@pytest.mark.parametrize("value", ["", "abc", "00001", "0000001"])
def test_invalid_project_id_is_rejected(client, data, headers, value):
    response = client.put(
        url(data), headers=headers, json={"authorised_project_id": value}
    )
    assert response.status_code == 422


def test_project_id_field_is_required(client, data, headers):
    assert client.put(url(data), headers=headers, json={}).status_code == 422


def test_nbs_without_grant_is_forbidden(client, database_session, data, headers):
    response = client.put(
        url(data, "02"), headers=headers, json={"authorised_project_id": "000001"}
    )
    assert response.status_code == 403
    assert database_session.get(NBS, data["nbs_02"]).authorised_project_id is None


def test_betreiberstandort_token_is_forbidden(client, data):
    token = create_jwt(
        sub="test",
        name="Standort",
        email="standort@example.com",
        nbs_access={},
        betreiberstandort="01",
    )
    response = client.put(
        url(data),
        headers={"Authorization": f"Bearer {token}"},
        json={"authorised_project_id": "000001"},
    )
    assert response.status_code == 403


def test_unknown_nbs_and_invalid_id(client, headers):
    body = {"authorised_project_id": "000001"}
    assert (
        client.put("/nbs/9999/authorised-project-id", headers=headers, json=body)
    ).status_code == 404
    assert (
        client.put("/nbs/0/authorised-project-id", headers=headers, json=body)
    ).status_code == 422


def test_unauthenticated_request_is_rejected(client, data):
    response = client.put(url(data), json={"authorised_project_id": "000001"})
    assert response.status_code == 401
