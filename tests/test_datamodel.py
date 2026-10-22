from sqlalchemy import inspect
from sqlmodel import func, select

from moira.features.betreiberstandorte.datamodel import BetreiberStandort
from moira.features.nbs.datamodel import NBS
from moira.features.org_units.datamodel import OrgUnit
from moira.features.research_units.datamodel import ResearchUnit
from moira.internal.fixtures import load_fixtures
from moira.internal.links import NBSToBetreiberStandort, ResearchUnitToBetreiberStandort


def test_all_tables_are_registered_with_original_names(database_session):
    inspector = inspect(database_session.get_bind())
    assert set(inspector.get_table_names()) == {
        "apikey",
        "betreiberstandort",
        "nbs",
        "orgunit",
        "researchunit",
        "nbstobetreiberstandort",
        "researchunittobetreiberstandort",
    }
    assert set(
        inspector.get_pk_constraint("nbstobetreiberstandort")["constrained_columns"]
    ) == {"nbs_id", "betreiberstandort_id"}
    assert {
        foreign_key["referred_table"]
        for foreign_key in inspector.get_foreign_keys("researchunittobetreiberstandort")
    } == {"researchunit", "betreiberstandort"}
    assert not next(
        column
        for column in inspector.get_columns("researchunit")
        if column["name"] == "parent_id"
    )["nullable"]


def test_fixtures_are_idempotent_and_cross_feature_relationships_work(database_session):
    load_fixtures(database_session)
    models = [
        NBS,
        BetreiberStandort,
        OrgUnit,
        ResearchUnit,
        NBSToBetreiberStandort,
        ResearchUnitToBetreiberStandort,
    ]
    counts = [
        database_session.exec(select(func.count()).select_from(model)).one()
        for model in models
    ]
    assert counts == [2, 2, 4, 3, 3, 3]
    load_fixtures(database_session)
    assert [
        database_session.exec(select(func.count()).select_from(model)).one()
        for model in models
    ] == counts

    site = database_session.exec(select(NBS).where(NBS.id_for_cid == "01")).one()
    assert {provider.id_for_cid for provider in site.allowed_betreiberstandorte} == {
        "01",
        "02",
    }
    assert all(
        site in provider.allowed_nbs for provider in site.allowed_betreiberstandorte
    )

    organization = database_session.exec(
        select(OrgUnit).where(OrgUnit.short_code == "INF")
    ).one()
    assert organization.nbs is site
    assert organization in site.org_units
    assert organization.parent.short_code == "FAK-IV"
    assert organization in organization.parent.children

    research = database_session.exec(
        select(ResearchUnit).where(ResearchUnit.short_code == "AC-SI-CS")
    ).one()
    assert research.nbs is site
    assert research in site.research_units
    assert research.parent is organization
    assert research in organization.research_units
    link = research.betreiberstandort_links[0]
    assert link.research_unit is research
    assert link.cid == "01-01-000001"
    assert link in link.betreiberstandort.research_unit_links
