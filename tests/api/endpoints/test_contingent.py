from datetime import UTC, datetime

import pytest
from dependency_injector.providers import Object

from moira.models import NBSContingent, OrgUnit, ResearchUnit, Resource
from moira.models.resource import ResourceType
from tests.api.endpoints.test_resource import betreiberstandort_headers
from tests.services.jwt.helper import multi_nbs_headers

NOW = datetime(2027, 3, 10, 14, 30, tzinfo=UTC)
START = datetime(2027, 1, 1, tzinfo=UTC)
END = datetime(2027, 12, 31, tzinfo=UTC)
TODAY = "2027-03-10T00:00:00Z"
TOMORROW = "2027-03-11T00:00:00Z"
END_ISO = "2027-12-31T00:00:00Z"

NBS_HEADERS = multi_nbs_headers({"01": ["01", "02"]})


@pytest.fixture(autouse=True)
def frozen_clock(container):
    with container.clock.override(Object(lambda: NOW)):
        yield


@pytest.fixture
def setup(database_session, data) -> dict[str, int]:
    resource = Resource(
        betreiberstandort_id=data["bs_01"],
        name="CPU",
        short_code="cpu",
        unit="h",
        unit_factor=1,
        type=ResourceType.CUMULATIVE,
    )
    other_resource = Resource(
        betreiberstandort_id=data["bs_03"],
        name="CPU",
        short_code="cpu",
        unit="h",
        unit_factor=1,
        type=ResourceType.CUMULATIVE,
    )
    database_session.add_all([resource, other_resource])
    database_session.commit()

    nbs_contingent = NBSContingent(
        nbs_id=data["nbs_01"],
        betreiberstandort_id=data["bs_01"],
        resource_id=resource.id,
        value=1000,
        start_date=START,
        end_date=END,
    )
    other_nbs_contingent = NBSContingent(
        nbs_id=data["nbs_02"],
        betreiberstandort_id=data["bs_03"],
        resource_id=other_resource.id,
        value=1000,
        start_date=START,
        end_date=END,
    )
    org_a = OrgUnit(name="A", short_code="A", nbs_id=data["nbs_01"])
    org_b = OrgUnit(name="B", short_code="B", nbs_id=data["nbs_01"])
    foreign_org = OrgUnit(name="F", short_code="F", nbs_id=data["nbs_02"])
    database_session.add_all(
        [nbs_contingent, other_nbs_contingent, org_a, org_b, foreign_org]
    )
    database_session.commit()

    research_r = ResearchUnit(
        name="R", short_code="R", nbs_id=data["nbs_01"], parent_id=org_a.id
    )
    research_s = ResearchUnit(
        name="S", short_code="S", nbs_id=data["nbs_01"], parent_id=org_a.id
    )
    database_session.add_all([research_r, research_s])
    database_session.commit()

    return {
        "nbs_contingent": nbs_contingent.id,
        "other_nbs_contingent": other_nbs_contingent.id,
        "org_a": org_a.id,
        "org_b": org_b.id,
        "foreign_org": foreign_org.id,
        "research_r": research_r.id,
        "research_s": research_s.id,
    }


def create(client, data, setup, headers=NBS_HEADERS, **overrides):
    return client.post(
        "/contingent",
        params={"nbs_id": data["nbs_01"]},
        headers=headers,
        json={
            "nbs_contingent_id": setup["nbs_contingent"],
            "org_unit_id": setup["org_a"],
            "relative_share": 1,
            **overrides,
        },
    )


def by_unit(response, key) -> dict[int, dict]:
    return {entry[key]: entry for entry in response.json()["contingents"]}


def test_first_contingent_runs_from_today_to_end_of_nbs_contingent(client, data, setup):
    response = create(client, data, setup)

    assert response.status_code == 200
    contingent = response.json()["contingent"]
    assert contingent["start_date"] == TODAY
    assert contingent["end_date"] == END_ISO
    assert contingent["relative_share"] == 1
    assert contingent["absolute_value"] == 1000


def test_first_contingent_starts_with_future_nbs_contingent(
    client, data, setup, database_session
):
    nbs_contingent = database_session.get(NBSContingent, setup["nbs_contingent"])
    nbs_contingent.start_date = datetime(2027, 6, 1, tzinfo=UTC)
    database_session.add(nbs_contingent)
    database_session.commit()

    response = create(client, data, setup)

    assert response.status_code == 200
    assert response.json()["contingent"]["start_date"] == "2027-06-01T00:00:00Z"


def test_new_phase_ends_running_one(client, data, setup):
    first = create(client, data, setup).json()["contingent"]
    second = create(client, data, setup, relative_share=3)

    assert second.status_code == 200
    # the first was created today and is still running, so the second is the next phase
    new = second.json()["contingent"]
    assert new["start_date"] == TOMORROW
    assert new["end_date"] == END_ISO

    listed = client.get(
        "/contingent", params={"nbs_id": data["nbs_01"]}, headers=NBS_HEADERS
    )
    phases = {entry["id"]: entry for entry in listed.json()["contingents"]}
    assert phases[first["id"]]["end_date"] == TOMORROW
    assert phases[new["id"]]["relative_share"] == 3


def test_changing_pending_phase_does_not_add_another(client, data, setup):
    create(client, data, setup)
    pending = create(client, data, setup, relative_share=3).json()["contingent"]
    again = create(client, data, setup, relative_share=5).json()["contingent"]

    assert again["id"] == pending["id"]
    assert again["relative_share"] == 5
    listed = client.get(
        "/contingent", params={"nbs_id": data["nbs_01"]}, headers=NBS_HEADERS
    )
    assert len(listed.json()["contingents"]) == 2


def test_absolute_values_follow_the_share_tree(client, data, setup):
    # example from models/contingent.py: A = 500, B = 500, R = 375, S = 125
    create(client, data, setup, org_unit_id=setup["org_a"])
    create(client, data, setup, org_unit_id=setup["org_b"])
    create(
        client,
        data,
        setup,
        org_unit_id=None,
        research_unit_id=setup["research_r"],
        relative_share=3,
    )
    create(
        client,
        data,
        setup,
        org_unit_id=None,
        research_unit_id=setup["research_s"],
        relative_share=1,
    )

    response = client.get(
        "/contingent", params={"nbs_id": data["nbs_01"]}, headers=NBS_HEADERS
    )

    assert {
        key: value["absolute_value"]
        for key, value in by_unit(response, "org_unit_id").items()
        if key is not None
    } == {setup["org_a"]: 500, setup["org_b"]: 500}
    assert {
        key: value["absolute_value"]
        for key, value in by_unit(response, "research_unit_id").items()
        if key is not None
    } == {setup["research_r"]: 375, setup["research_s"]: 125}


def test_unit_below_org_unit_without_share_is_rejected(client, data, setup):
    response = create(
        client,
        data,
        setup,
        org_unit_id=None,
        research_unit_id=setup["research_r"],
    )
    assert response.status_code == 422
    assert "parent org unit 'A' has no contingent" in response.json()["detail"]


def test_unknown_unit_is_reported_as_not_found(client, data, setup):
    response = create(client, data, setup, org_unit_id=99999)
    assert response.status_code == 422
    assert response.json()["detail"] == "Org unit 99999 not found"


def test_absolute_value_is_rounded_down(client, data, setup):
    for unit in ("org_a", "org_b"):
        create(client, data, setup, org_unit_id=setup[unit], relative_share=1)
    create(client, data, setup, org_unit_id=None, research_unit_id=setup["research_r"])
    third = create(
        client,
        data,
        setup,
        org_unit_id=None,
        research_unit_id=setup["research_s"],
        relative_share=2,
    )
    # 1000 * 1/2 * 2/3
    assert third.json()["contingent"]["absolute_value"] == 333


def test_nbs_lists_and_gets_by_id(client, data, setup):
    created = create(client, data, setup).json()["contingent"]

    listed = client.get(
        "/contingent", params={"nbs_id": data["nbs_01"]}, headers=NBS_HEADERS
    )
    assert [entry["id"] for entry in listed.json()["contingents"]] == [created["id"]]

    single = client.get(
        f"/contingent/{created['id']}",
        params={"nbs_id": data["nbs_01"]},
        headers=NBS_HEADERS,
    )
    assert single.status_code == 200
    assert single.json()["contingent"] == created


def test_nbs_needs_nbs_id_and_access(client, data, setup):
    assert client.get("/contingent", headers=NBS_HEADERS).status_code == 422
    denied = client.get(
        "/contingent",
        params={"nbs_id": data["nbs_02"]},
        headers=NBS_HEADERS,
    )
    assert denied.status_code == 403


def test_betreiberstandort_reads_own_contingents_of_all_nbs(client, data, setup):
    created = create(client, data, setup).json()["contingent"]

    own = client.get("/contingent", headers=betreiberstandort_headers("01"))
    assert [entry["id"] for entry in own.json()["contingents"]] == [created["id"]]
    other = client.get("/contingent", headers=betreiberstandort_headers("03"))
    assert other.json()["contingents"] == []

    single = client.get(
        f"/contingent/{created['id']}", headers=betreiberstandort_headers("01")
    )
    assert single.status_code == 200
    hidden = client.get(
        f"/contingent/{created['id']}", headers=betreiberstandort_headers("03")
    )
    assert hidden.status_code == 404


def test_betreiberstandort_cannot_create(client, data, setup):
    response = create(client, data, setup, headers=betreiberstandort_headers("01"))
    assert response.status_code == 403


def test_unknown_or_foreign_nbs_contingent_is_not_found(client, data, setup):
    foreign = create(
        client, data, setup, nbs_contingent_id=setup["other_nbs_contingent"]
    )
    assert foreign.status_code == 404
    unknown = create(client, data, setup, nbs_contingent_id=9999)
    assert unknown.status_code == 404


def test_unit_of_other_nbs_is_rejected(client, data, setup):
    response = create(client, data, setup, org_unit_id=setup["foreign_org"])
    assert response.status_code == 422


@pytest.mark.parametrize(
    "overrides",
    [
        {"relative_share": 0},
        {"org_unit_id": None},
        {"research_unit_id": 1},
    ],
)
def test_invalid_requests_are_rejected(client, data, setup, overrides):
    assert create(client, data, setup, **overrides).status_code == 422


def test_expired_nbs_contingent_is_rejected(client, data, setup, database_session):
    nbs_contingent = database_session.get(NBSContingent, setup["nbs_contingent"])
    nbs_contingent.end_date = datetime(2027, 3, 10, tzinfo=UTC)
    database_session.add(nbs_contingent)
    database_session.commit()

    assert create(client, data, setup).status_code == 422


def test_requires_token(client, data, setup):
    assert client.get("/contingent").status_code == 401


def phases(client, data, setup) -> dict[tuple[str, int], list[dict]]:
    response = client.get(
        "/contingent", params={"nbs_id": data["nbs_01"]}, headers=NBS_HEADERS
    )
    result: dict[tuple[str, int], list[dict]] = {}
    for entry in response.json()["contingents"]:
        key = (
            ("org", entry["org_unit_id"])
            if entry["org_unit_id"]
            else ("research", entry["research_unit_id"])
        )
        result.setdefault(key, []).append(entry)
    return result


def create_tree(client, data, setup):
    # A (1) and B (1) below the root, R (3) and S (1) below A
    create(client, data, setup, org_unit_id=setup["org_a"])
    create(client, data, setup, org_unit_id=setup["org_b"])
    for unit, share in (("research_r", 3), ("research_s", 1)):
        create(
            client,
            data,
            setup,
            org_unit_id=None,
            research_unit_id=setup[unit],
            relative_share=share,
        )


def test_changing_a_share_moves_siblings_and_everything_below_to_a_new_phase(
    client, data, setup
):
    create_tree(client, data, setup)
    # the structure is only a day old, so use the next day for the change
    with_later_clock = datetime(2027, 3, 11, 9, tzinfo=UTC)
    client.app.state.container.clock.override(Object(lambda: with_later_clock))

    response = create(client, data, setup, org_unit_id=setup["org_a"], relative_share=2)
    assert response.status_code == 200

    result = phases(client, data, setup)
    new_start = "2027-03-12T00:00:00Z"
    for key in (
        ("org", setup["org_a"]),
        ("org", setup["org_b"]),
        ("research", setup["research_r"]),
        ("research", setup["research_s"]),
    ):
        old, new = result[key]
        assert old["end_date"] == new_start, key
        assert new["start_date"] == new_start, key
        assert new["end_date"] == END_ISO, key
    # the relative shares of the untouched units are carried over
    assert result[("org", setup["org_b"])][1]["relative_share"] == 1
    assert result[("research", setup["research_r"])][1]["relative_share"] == 3
    # A = 1000 * 2/3, B = 1000 * 1/3, R = A * 3/4, S = A * 1/4
    assert {key: value[-1]["absolute_value"] for key, value in result.items()} == {
        ("org", setup["org_a"]): 666,
        ("org", setup["org_b"]): 333,
        ("research", setup["research_r"]): 500,
        ("research", setup["research_s"]): 166,
    }
    # the history shows what was valid before
    assert result[("org", setup["org_a"])][0]["absolute_value"] == 500
    assert result[("research", setup["research_r"])][0]["absolute_value"] == 375


def test_units_of_other_branches_keep_their_phase(client, data, setup):
    create_tree(client, data, setup)
    with_later_clock = datetime(2027, 3, 11, 9, tzinfo=UTC)
    client.app.state.container.clock.override(Object(lambda: with_later_clock))

    # S below A changes: only R is a sibling, A and B are untouched
    create(
        client,
        data,
        setup,
        org_unit_id=None,
        research_unit_id=setup["research_s"],
        relative_share=3,
    )

    result = phases(client, data, setup)
    assert len(result[("org", setup["org_a"])]) == 1
    assert len(result[("org", setup["org_b"])]) == 1
    assert len(result[("research", setup["research_r"])]) == 2
    assert len(result[("research", setup["research_s"])]) == 2
    assert result[("research", setup["research_r"])][-1]["absolute_value"] == 250
    assert result[("research", setup["research_s"])][-1]["absolute_value"] == 250


def test_correcting_on_the_same_day_does_not_move_siblings_again(client, data, setup):
    create_tree(client, data, setup)
    with_later_clock = datetime(2027, 3, 11, 9, tzinfo=UTC)
    client.app.state.container.clock.override(Object(lambda: with_later_clock))

    create(client, data, setup, org_unit_id=setup["org_a"], relative_share=2)
    create(client, data, setup, org_unit_id=setup["org_a"], relative_share=3)

    result = phases(client, data, setup)
    assert all(len(value) == 2 for value in result.values())
    assert result[("org", setup["org_a"])][-1]["relative_share"] == 3
    # A = 1000 * 3/4
    assert result[("org", setup["org_a"])][-1]["absolute_value"] == 750


@pytest.mark.parametrize("method, path", [("GET", "/contingent/0")])
def test_non_positive_path_id_is_rejected(client, data, method, path):
    response = client.request(
        method, path, params={"nbs_id": data["nbs_01"]}, headers=NBS_HEADERS, json={}
    )
    assert response.status_code == 422
