from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException

from moira.features.api_keys.auth import get_api_key_scope
from moira.features.api_keys.service import ApiKeyService
from moira.features.org_units.datamodel import OrgUnit
from moira.features.org_units.service import OrgUnitService
from moira.features.research_units.datamodel import ResearchUnit
from moira.features.research_units.service import ResearchUnitService


def test_key_is_valid_for_one_year(database_session, data):
    service = ApiKeyService(database_session)
    now = datetime.now(UTC)
    created = service.create_api_key("test", data["bs_01"], now=now)

    assert created.api_key.key_hash != created.plain_key
    assert created.api_key.betreiberstandort_id == data["bs_01"]

    assert service.get_valid_api_key(created.plain_key, now=now) is not None
    assert (
        service.get_valid_api_key(
            created.plain_key, now=now + timedelta(days=365) - timedelta(seconds=1)
        )
        is not None
    )
    assert (
        service.get_valid_api_key(created.plain_key, now=now + timedelta(days=365))
        is None
    )


def test_unknown_and_revoked_keys_are_invalid(database_session, data):
    service = ApiKeyService(database_session)
    created = service.create_api_key("test", data["bs_01"])

    assert service.get_valid_api_key("moira_unknown") is None

    service.revoke_api_key(created.api_key)
    assert service.get_valid_api_key(created.plain_key) is None


def test_scope_contains_betreiberstandort(database_session, data):
    created = ApiKeyService(database_session).create_api_key("test", data["bs_02"])

    scope = get_api_key_scope(created.plain_key, database_session)

    assert scope.betreiberstandort_id == data["bs_02"]


@pytest.mark.parametrize("plain_key", [None, "", "moira_wrong"])
def test_scope_rejects_missing_and_invalid_key(database_session, data, plain_key):
    with pytest.raises(HTTPException) as exc_info:
        get_api_key_scope(plain_key, database_session)

    assert exc_info.value.status_code == 401


def test_units_of_all_nbs_related_to_betreiberstandort(database_session, data):
    # bs_01 is linked to nbs_01 only, bs_03 to nbs_02 only
    units = {}
    for nbs in ("nbs_01", "nbs_02"):
        org_unit = OrgUnit(name=f"O-{nbs}", short_code="O", nbs_id=data[nbs])
        database_session.add(org_unit)
        database_session.flush()
        research_unit = ResearchUnit(
            name=f"R-{nbs}", short_code="R", nbs_id=data[nbs], parent_id=org_unit.id
        )
        database_session.add(research_unit)
        units[nbs] = (org_unit, research_unit)
    database_session.commit()

    service = OrgUnitService(database_session)

    assert [
        o.name for o in service.get_org_units_for_betreiberstandort(data["bs_01"])
    ] == ["O-nbs_01"]
    assert [
        r.name
        for r in ResearchUnitService(
            database_session
        ).get_research_units_for_betreiberstandort(data["bs_01"])
    ] == ["R-nbs_01"]
    assert [
        o.name for o in service.get_org_units_for_betreiberstandort(data["bs_03"])
    ] == ["O-nbs_02"]


def test_betreiberstandort_without_nbs_sees_nothing(database_session, data):
    database_session.add(OrgUnit(name="O", short_code="O", nbs_id=data["nbs_01"]))
    database_session.commit()

    service = OrgUnitService(database_session)

    assert service.get_org_units_for_betreiberstandort(9999) == []
    assert (
        ResearchUnitService(database_session).get_research_units_for_betreiberstandort(
            9999
        )
        == []
    )
