"""
Integration test of the contingent assignment and the calculation of the absolute values.

Only the API is used (no direct database inserts apart from the Betreiberstandort and
the NBS, which have no endpoints for creation). The scenario:

    Betreiberstandort Alpha offers the resources CPU, GB300, GH200 and project storage.
    NBS Siegen has a contingent at Alpha from 2026-12-01 until 2031-11-30.

    Institut Physik                                   (1/1/1/1)
        Fachbereich Theoretische Physik               (1/1/1/1)
            AG Meier (research unit)                  (2/1/1/1)
            AG Müller (research unit)                 (1/2/3/2)
        Fachbereich Praktische Physik                 (1/1/1/1)
"""

from datetime import UTC, datetime

import pytest
from dependency_injector.providers import Object

from moira.models import NBS, BetreiberStandort, NBSToBetreiberStandort
from tests.api.endpoints.test_resource import betreiberstandort_headers
from tests.services.jwt.helper import multi_nbs_headers

TERABYTE = 10**12

CONTINGENT_START = "2026-12-01T00:00:00Z"
CONTINGENT_END = "2031-11-30T00:00:00Z"

# order of the shares in the scenario table
RESOURCES = ("cpu", "gb300", "gh200", "storage")

# (name, short_code, unit, unit_factor, type, total in the base unit)
RESOURCE_DEFINITIONS = {
    "cpu": ("CPU Core Stunden", "cpu", "Millionen", 10**6, "cumulative", 100 * 10**6),
    "gb300": ("GPU GB300", "gb300", "Tausend", 10**3, "cumulative", 100 * 10**3),
    "gh200": ("GPU GH200", "gh200", "Tausend", 10**3, "cumulative", 100 * 10**3),
    "storage": (
        "Projektspeicher",
        "storage",
        "TB",
        TERABYTE,
        "snapshot",
        10 * TERABYTE,
    ),
}

# share per resource, in the order of RESOURCES
SHARES = {
    "institut": (1, 1, 1, 1),
    "theoretisch": (1, 1, 1, 1),
    "praktisch": (1, 1, 1, 1),
    "meier": (2, 1, 1, 1),
    "mueller": (1, 2, 3, 2),
}

# Expected absolute values in the base unit (bytes for the storage), rounded down.
# Exact fractions are noted next to the values that are not whole numbers.
EXPECTED = {
    "institut": (100 * 10**6, 100 * 10**3, 100 * 10**3, 10 * TERABYTE),
    "theoretisch": (50 * 10**6, 50 * 10**3, 50 * 10**3, 5 * TERABYTE),
    "praktisch": (50 * 10**6, 50 * 10**3, 50 * 10**3, 5 * TERABYTE),
    # 50M * 2/3, 50k * 1/3, 50k * 1/4, 5 TB * 1/3
    "meier": (33_333_333, 16_666, 12_500, 1_666_666_666_666),
    # 50M * 1/3, 50k * 2/3, 50k * 3/4, 5 TB * 2/3
    "mueller": (16_666_666, 33_333, 37_500, 3_333_333_333_333),
}


@pytest.fixture(autouse=True)
def frozen_clock(container):
    # before the start of the NBSContingent, so that the contingents start with it
    with container.services.clock.override(
        Object(lambda: datetime(2026, 11, 15, tzinfo=UTC))
    ):
        yield


@pytest.fixture
def alpha_siegen(database_session) -> dict[str, int]:
    alpha = BetreiberStandort(name="Alpha", short_code="ALPHA", id_for_cid="01")
    siegen = NBS(name="Universität Siegen", short_code="UNI-SI", id_for_cid="01")
    database_session.add_all([alpha, siegen])
    database_session.commit()
    database_session.add(
        NBSToBetreiberStandort(nbs_id=siegen.id, betreiberstandort_id=alpha.id)
    )
    database_session.commit()
    return {"alpha": alpha.id, "siegen": siegen.id}


def post(client, url, headers, json, **params):
    response = client.post(url, headers=headers, json=json, params=params)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def scenario(client, alpha_siegen):
    bs_headers = betreiberstandort_headers("01")
    nbs_headers = multi_nbs_headers({"01": ["01"]})
    nbs_id = alpha_siegen["siegen"]

    # resources and the contingents of the NBS at the Betreiberstandort Alpha
    nbs_contingents = {}
    for key in RESOURCES:
        name, short_code, unit, unit_factor, type_, total = RESOURCE_DEFINITIONS[key]
        resource = post(
            client,
            "/resource",
            bs_headers,
            {
                "name": name,
                "short_code": short_code,
                "unit": unit,
                "unit_factor": unit_factor,
                "type": type_,
            },
        )["resource"]
        nbs_contingents[key] = post(
            client,
            "/nbs-contingent",
            bs_headers,
            {
                "nbs_id": nbs_id,
                "resource_id": resource["id"],
                "value": total,
                "start_date": CONTINGENT_START,
                "end_date": CONTINGENT_END,
            },
        )["nbs_contingent"]["id"]

    # structure of the NBS
    def org_unit(name, short_code, parent=None):
        return post(
            client,
            "/org-unit",
            nbs_headers,
            {
                "name": name,
                "short_code": short_code,
                "parent_id": parent and parent["id"],
            },
            nbs_id=nbs_id,
        )["org-unit"]

    def research_unit(name, short_code, parent):
        return post(
            client,
            "/research-unit",
            nbs_headers,
            {"name": name, "short_code": short_code, "parent_id": parent["id"]},
            nbs_id=nbs_id,
        )["research-unit"]

    institut = org_unit("Institut Physik", "phys")
    theoretisch = org_unit("Fachbereich Theoretische Physik", "tp", institut)
    praktisch = org_unit("Fachbereich Praktische Physik", "pp", institut)
    meier = research_unit("AG Meier", "meier", theoretisch)
    mueller = research_unit("AG Müller", "mueller", theoretisch)

    units = {
        "institut": ("org_unit_id", institut),
        "theoretisch": ("org_unit_id", theoretisch),
        "praktisch": ("org_unit_id", praktisch),
        "meier": ("research_unit_id", meier),
        "mueller": ("research_unit_id", mueller),
    }

    # assign the shares top down
    contingents: dict[tuple[str, str], dict] = {}
    for unit_key in ("institut", "theoretisch", "praktisch", "meier", "mueller"):
        field, unit = units[unit_key]
        for resource_key, share in zip(RESOURCES, SHARES[unit_key], strict=True):
            contingents[(unit_key, resource_key)] = post(
                client,
                "/contingent",
                nbs_headers,
                {
                    "nbs_contingent_id": nbs_contingents[resource_key],
                    field: unit["id"],
                    "relative_share": share,
                },
                nbs_id=nbs_id,
            )["contingent"]

    return {
        "nbs_id": nbs_id,
        "nbs_headers": nbs_headers,
        "bs_headers": bs_headers,
        "nbs_contingents": nbs_contingents,
        "units": units,
        "contingents": contingents,
    }


def absolute_values(contingents: list[dict], scenario) -> dict[tuple[str, str], int]:
    """Map the contingents of a response back to (unit, resource) keys."""
    resource_by_nbs_contingent = {v: k for k, v in scenario["nbs_contingents"].items()}
    unit_by_id = {
        (field, unit["id"]): key for key, (field, unit) in scenario["units"].items()
    }
    result = {}
    for contingent in contingents:
        field = "org_unit_id" if contingent["org_unit_id"] else "research_unit_id"
        unit_key = unit_by_id[(field, contingent[field])]
        resource_key = resource_by_nbs_contingent[contingent["nbs_contingent_id"]]
        result[(unit_key, resource_key)] = contingent["absolute_value"]
    return result


EXPECTED_BY_KEY = {
    (unit, resource): value
    for unit, values in EXPECTED.items()
    for resource, value in zip(RESOURCES, values, strict=True)
}


def test_created_contingents_span_the_whole_nbs_contingent(scenario):
    assert len(scenario["contingents"]) == len(EXPECTED_BY_KEY)
    for contingent in scenario["contingents"].values():
        assert contingent["start_date"] == CONTINGENT_START
        assert contingent["end_date"] == CONTINGENT_END


def test_nbs_sees_the_expected_absolute_values(client, scenario):
    response = client.get(
        "/contingent",
        params={"nbs_id": scenario["nbs_id"]},
        headers=scenario["nbs_headers"],
    )

    assert response.status_code == 200
    assert absolute_values(response.json()["contingents"], scenario) == EXPECTED_BY_KEY


def test_betreiberstandort_sees_the_expected_absolute_values(client, scenario):
    response = client.get("/contingent", headers=scenario["bs_headers"])

    assert response.status_code == 200
    assert absolute_values(response.json()["contingents"], scenario) == EXPECTED_BY_KEY


def test_single_contingents_have_the_expected_absolute_values(client, scenario):
    for key, expected in EXPECTED_BY_KEY.items():
        contingent_id = scenario["contingents"][key]["id"]
        for headers, params in (
            (scenario["nbs_headers"], {"nbs_id": scenario["nbs_id"]}),
            (scenario["bs_headers"], {}),
        ):
            response = client.get(
                f"/contingent/{contingent_id}", params=params, headers=headers
            )
            assert response.status_code == 200
            assert response.json()["contingent"]["absolute_value"] == expected, key


def test_siblings_add_up_to_their_parent(client, scenario):
    # rounding down may lose single units, but never create any
    response = client.get("/contingent", headers=scenario["bs_headers"])
    values = absolute_values(response.json()["contingents"], scenario)

    for resource in RESOURCES:
        assert (
            values[("theoretisch", resource)] + values[("praktisch", resource)]
            == (values[("institut", resource)])
        )
        research = values[("meier", resource)] + values[("mueller", resource)]
        assert 0 <= values[("theoretisch", resource)] - research < 2


# --- change on 2027-05-01 ------------------------------------------------------------
#
#     Institut Physik                                   (1/1/1/1)
#         Fachbereich Theoretische Physik               (1/1/1/1)
#             AG Meier                                  (2/1/1/1)
#             AG Müller                                 (1/2/3/2)
#             AG Schneidereith (new)                    (3/2/1/5)
#         Fachbereich Praktische Physik                 (1/1/1/1)
#             AG Schmidt (new)                          (1/1/1/1)
#
# The shares of AG Meier and AG Müller are not touched, but a new sibling changes their
# fraction. A contingent is calculated at its start, so the API gives them a new phase
# (with the same share) on its own that starts together with the new units.

CHANGE_DAY = datetime(2027, 5, 1, tzinfo=UTC)
NEXT_PHASE_START = "2027-05-02T00:00:00Z"

CHANGED_SHARES = {
    "schneidereith": (3, 2, 1, 5),
    "schmidt": (1, 1, 1, 1),
}

EXPECTED_AFTER_CHANGE = {
    "institut": (100 * 10**6, 100 * 10**3, 100 * 10**3, 10 * TERABYTE),
    "theoretisch": (50 * 10**6, 50 * 10**3, 50 * 10**3, 5 * TERABYTE),
    "praktisch": (50 * 10**6, 50 * 10**3, 50 * 10**3, 5 * TERABYTE),
    # 50M * 2/6, 50k * 1/5, 50k * 1/5, 5 TB * 1/8
    "meier": (16_666_666, 10_000, 10_000, 625_000_000_000),
    # 50M * 1/6, 50k * 2/5, 50k * 3/5, 5 TB * 2/8
    "mueller": (8_333_333, 20_000, 30_000, 1_250_000_000_000),
    # 50M * 3/6, 50k * 2/5, 50k * 1/5, 5 TB * 5/8
    "schneidereith": (25 * 10**6, 20_000, 10_000, 3_125_000_000_000),
    # the only child of Praktische Physik gets all of it
    "schmidt": (50 * 10**6, 50 * 10**3, 50 * 10**3, 5 * TERABYTE),
}

EXPECTED_AFTER_CHANGE_BY_KEY = {
    (unit, resource): value
    for unit, values in EXPECTED_AFTER_CHANGE.items()
    for resource, value in zip(RESOURCES, values, strict=True)
}


@pytest.fixture
def after_change(client, container, scenario):
    nbs_id = scenario["nbs_id"]
    nbs_headers = scenario["nbs_headers"]
    units = dict(scenario["units"])

    with container.services.clock.override(Object(lambda: CHANGE_DAY)):
        for key, name, short_code, parent_key in (
            ("schneidereith", "AG Schneidereith", "schneider", "theoretisch"),
            ("schmidt", "AG Schmidt", "schmidt", "praktisch"),
        ):
            units[key] = (
                "research_unit_id",
                post(
                    client,
                    "/research-unit",
                    nbs_headers,
                    {
                        "name": name,
                        "short_code": short_code,
                        "parent_id": units[parent_key][1]["id"],
                    },
                    nbs_id=nbs_id,
                )["research-unit"],
            )

        for unit_key, unit_shares in CHANGED_SHARES.items():
            field, unit = units[unit_key]
            for resource_key, share in zip(RESOURCES, unit_shares, strict=True):
                post(
                    client,
                    "/contingent",
                    nbs_headers,
                    {
                        "nbs_contingent_id": scenario["nbs_contingents"][resource_key],
                        field: unit["id"],
                        "relative_share": share,
                    },
                    nbs_id=nbs_id,
                )

    return {**scenario, "units": units}


def phases_by_key(contingents: list[dict], scenario) -> dict[tuple[str, str], list]:
    """All phases per (unit, resource), the oldest first."""
    resource_by_nbs_contingent = {v: k for k, v in scenario["nbs_contingents"].items()}
    unit_by_id = {
        (field, unit["id"]): key for key, (field, unit) in scenario["units"].items()
    }
    result: dict[tuple[str, str], list[dict]] = {}
    for contingent in contingents:
        field = "org_unit_id" if contingent["org_unit_id"] else "research_unit_id"
        key = (
            unit_by_id[(field, contingent[field])],
            resource_by_nbs_contingent[contingent["nbs_contingent_id"]],
        )
        result.setdefault(key, []).append(contingent)
    for phases in result.values():
        phases.sort(key=lambda phase: phase["start_date"])
    return result


def all_phases(client, after_change, headers, **params):
    response = client.get("/contingent", params=params, headers=headers)
    assert response.status_code == 200
    return phases_by_key(response.json()["contingents"], after_change)


@pytest.mark.parametrize("role", ["nbs", "betreiberstandort"])
def test_after_change_current_phases_have_the_expected_absolute_values(
    client, after_change, role
):
    if role == "nbs":
        phases = all_phases(
            client,
            after_change,
            after_change["nbs_headers"],
            nbs_id=after_change["nbs_id"],
        )
    else:
        phases = all_phases(client, after_change, after_change["bs_headers"])

    assert {key: value[-1]["absolute_value"] for key, value in phases.items()} == (
        EXPECTED_AFTER_CHANGE_BY_KEY
    )
    # every current phase runs until the end of the NBSContingent
    assert all(value[-1]["end_date"] == CONTINGENT_END for value in phases.values())


def test_unchanged_and_new_units_have_a_single_phase(client, after_change):
    phases = all_phases(client, after_change, after_change["bs_headers"])

    for unit in ("institut", "theoretisch", "praktisch"):
        for resource in RESOURCES:
            (phase,) = phases[(unit, resource)]
            assert phase["start_date"] == CONTINGENT_START
    for unit in ("schneidereith", "schmidt"):
        for resource in RESOURCES:
            (phase,) = phases[(unit, resource)]
            assert phase["start_date"] == NEXT_PHASE_START


def test_changed_shares_end_the_old_phase_and_keep_its_history(client, after_change):
    phases = all_phases(client, after_change, after_change["bs_headers"])

    for unit in ("meier", "mueller"):
        for resource in RESOURCES:
            old, new = phases[(unit, resource)]
            # no gap and no overlap between the phases
            assert old["start_date"] == CONTINGENT_START
            assert old["end_date"] == NEXT_PHASE_START
            assert new["start_date"] == NEXT_PHASE_START
            assert new["end_date"] == CONTINGENT_END
            # the old phase still shows what was valid back then
            expected_old = EXPECTED_BY_KEY[(unit, resource)]
            expected_new = EXPECTED_AFTER_CHANGE_BY_KEY[(unit, resource)]
            assert old["absolute_value"] == expected_old, (unit, resource)
            assert new["absolute_value"] == expected_new, (unit, resource)


def test_after_change_siblings_add_up_to_their_parent(client, after_change):
    phases = all_phases(client, after_change, after_change["bs_headers"])
    current = {key: value[-1]["absolute_value"] for key, value in phases.items()}

    for resource in RESOURCES:
        assert (
            current[("theoretisch", resource)] + current[("praktisch", resource)]
            == current[("institut", resource)]
        )
        research = sum(
            current[(unit, resource)] for unit in ("meier", "mueller", "schneidereith")
        )
        assert 0 <= current[("theoretisch", resource)] - research < 3
        assert current[("schmidt", resource)] == current[("praktisch", resource)]


# --- redistribution on 2027-11-15 ----------------------------------------------------
#
#     Institut Physik                                   (1/1/1/1)
#         Fachbereich Theoretische Physik               (3/1/1/1)   CPU 1 -> 3
#             AG Meier, AG Müller, AG Schneidereith     (unchanged)
#         Fachbereich Praktische Physik                 (1/1/1/2)   storage 1 -> 2
#             AG Schmidt                                (unchanged)
#
# Only two shares are posted. Everything that depends on them (the siblings and the units
# below) is continued in a new phase by the API.

REDISTRIBUTION_DAY = datetime(2027, 11, 15, tzinfo=UTC)
REDISTRIBUTION_START = "2027-11-16T00:00:00Z"

REDISTRIBUTED_SHARES = (("theoretisch", "cpu", 3), ("praktisch", "storage", 2))

# Expected absolute values, rounded down. The exact fractions are noted next to them.
EXPECTED_AFTER_REDISTRIBUTION = {
    "institut": (100 * 10**6, 100 * 10**3, 100 * 10**3, 10 * TERABYTE),
    # CPU 100M * 3/4; storage 10 TB * 1/3
    "theoretisch": (75 * 10**6, 50 * 10**3, 50 * 10**3, 3_333_333_333_333),
    # CPU 100M * 1/4; storage 10 TB * 2/3
    "praktisch": (25 * 10**6, 50 * 10**3, 50 * 10**3, 6_666_666_666_666),
    # CPU 75M * 2/6; storage 10 TB * 1/3 * 1/8
    "meier": (25 * 10**6, 10_000, 10_000, 416_666_666_666),
    # CPU 75M * 1/6; storage 10 TB * 1/3 * 2/8
    "mueller": (12_500_000, 20_000, 30_000, 833_333_333_333),
    # CPU 75M * 3/6; storage 10 TB * 1/3 * 5/8
    "schneidereith": (37_500_000, 20_000, 10_000, 2_083_333_333_333),
    # the only child of Praktische Physik gets all of it
    "schmidt": (25 * 10**6, 50 * 10**3, 50 * 10**3, 6_666_666_666_666),
}

EXPECTED_AFTER_REDISTRIBUTION_BY_KEY = {
    (unit, resource): value
    for unit, values in EXPECTED_AFTER_REDISTRIBUTION.items()
    for resource, value in zip(RESOURCES, values, strict=True)
}

# What depends on the changed shares: everything below Institut Physik for CPU and storage
CONTINUED_IN_REDISTRIBUTION = {
    (unit, resource)
    for unit in (
        "theoretisch",
        "praktisch",
        "meier",
        "mueller",
        "schneidereith",
        "schmidt",
    )
    for resource in ("cpu", "storage")
}


@pytest.fixture
def after_redistribution(client, container, after_change):
    with container.services.clock.override(Object(lambda: REDISTRIBUTION_DAY)):
        for unit_key, resource_key, share in REDISTRIBUTED_SHARES:
            field, unit = after_change["units"][unit_key]
            post(
                client,
                "/contingent",
                after_change["nbs_headers"],
                {
                    "nbs_contingent_id": after_change["nbs_contingents"][resource_key],
                    field: unit["id"],
                    "relative_share": share,
                },
                nbs_id=after_change["nbs_id"],
            )
    return after_change


@pytest.mark.parametrize("role", ["nbs", "betreiberstandort"])
def test_after_redistribution_current_phases_have_the_expected_absolute_values(
    client, after_redistribution, role
):
    if role == "nbs":
        phases = all_phases(
            client,
            after_redistribution,
            after_redistribution["nbs_headers"],
            nbs_id=after_redistribution["nbs_id"],
        )
    else:
        phases = all_phases(
            client, after_redistribution, after_redistribution["bs_headers"]
        )

    assert {key: value[-1]["absolute_value"] for key, value in phases.items()} == (
        EXPECTED_AFTER_REDISTRIBUTION_BY_KEY
    )
    assert all(value[-1]["end_date"] == CONTINGENT_END for value in phases.values())


def test_redistribution_only_continues_what_depends_on_the_changed_shares(
    client, after_redistribution
):
    phases = all_phases(
        client, after_redistribution, after_redistribution["bs_headers"]
    )

    for key, value in phases.items():
        # AG Meier and AG Müller already have a phase starting on 2027-05-02.
        before = 2 if key[0] in ("meier", "mueller") else 1
        if key not in CONTINUED_IN_REDISTRIBUTION:
            assert len(value) == before, key
            continue

        assert len(value) == before + 1, key
        old, new = value[-2], value[-1]
        # no gap and no overlap, and the old phase keeps the value valid back then
        assert old["end_date"] == REDISTRIBUTION_START, key
        assert new["start_date"] == REDISTRIBUTION_START, key
        assert old["absolute_value"] == EXPECTED_AFTER_CHANGE_BY_KEY[key], key


def test_redistributed_shares_are_applied_and_the_others_carried_over(
    client, after_redistribution
):
    phases = all_phases(
        client, after_redistribution, after_redistribution["bs_headers"]
    )
    current = {key: value[-1]["relative_share"] for key, value in phases.items()}

    for unit, shares in {**SHARES, **CHANGED_SHARES}.items():
        for resource, share in zip(RESOURCES, shares, strict=True):
            expected = {("theoretisch", "cpu"): 3, ("praktisch", "storage"): 2}.get(
                (unit, resource), share
            )
            assert current[(unit, resource)] == expected, (unit, resource)


def test_after_redistribution_siblings_add_up_to_their_parent(
    client, after_redistribution
):
    phases = all_phases(
        client, after_redistribution, after_redistribution["bs_headers"]
    )
    current = {key: value[-1]["absolute_value"] for key, value in phases.items()}

    for resource in RESOURCES:
        assert (
            0
            <= current[("institut", resource)]
            - (current[("theoretisch", resource)] + current[("praktisch", resource)])
            < 2
        )
        research = sum(
            current[(unit, resource)] for unit in ("meier", "mueller", "schneidereith")
        )
        assert 0 <= current[("theoretisch", resource)] - research < 3
        assert current[("schmidt", resource)] == current[("praktisch", resource)]
