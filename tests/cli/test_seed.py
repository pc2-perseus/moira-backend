import pytest
from pydantic import ValidationError
from sqlmodel import Session, select

from moira.cli.seed import SeedData, apply_seed_data
from moira.models import NBS, BetreiberStandort, NBSToBetreiberStandort

DATA = {
    "betreiberstandorte": [
        {"id_for_cid": "01", "name": "Alpha", "short_code": "A"},
        {"id_for_cid": "02", "name": "Beta", "short_code": "B"},
    ],
    "nbs": [
        {
            "id_for_cid": "01",
            "name": "Siegen",
            "short_code": "SI",
            "betreiberstandorte": ["01", "02"],
        },
        {"id_for_cid": "02", "name": "Münster", "short_code": "MS"},
    ],
}


def test_seed_creates_and_is_idempotent(database_session: Session):
    data = SeedData.model_validate(DATA)

    stats = apply_seed_data(database_session, data)
    database_session.commit()
    assert stats["betreiberstandorte created"] == 2
    assert stats["nbs created"] == 2
    assert stats["links created"] == 2

    assert apply_seed_data(database_session, data) == {}
    assert len(database_session.exec(select(BetreiberStandort)).all()) == 2
    assert len(database_session.exec(select(NBS)).all()) == 2
    assert len(database_session.exec(select(NBSToBetreiberStandort)).all()) == 2


def test_seed_updates_names(database_session: Session):
    apply_seed_data(database_session, SeedData.model_validate(DATA))
    changed = {**DATA, "nbs": [{**DATA["nbs"][1], "name": "Neu"}]}

    stats = apply_seed_data(database_session, SeedData.model_validate(changed))

    assert stats["nbs updated"] == 1
    nbs = database_session.exec(select(NBS).where(NBS.id_for_cid == "02")).one()
    assert nbs.name == "Neu"


def test_unknown_reference_is_rejected():
    invalid = {**DATA, "nbs": [{**DATA["nbs"][0], "betreiberstandorte": ["99"]}]}
    with pytest.raises(ValidationError, match="unknown"):
        SeedData.model_validate(invalid)


def test_duplicates_are_rejected():
    invalid = {**DATA, "nbs": [DATA["nbs"][0], DATA["nbs"][0]]}
    with pytest.raises(ValidationError, match="duplicate"):
        SeedData.model_validate(invalid)


def test_invalid_code_is_rejected():
    invalid = {
        "betreiberstandorte": [{**DATA["betreiberstandorte"][0], "id_for_cid": "1"}]
    }
    with pytest.raises(ValidationError):
        SeedData.model_validate(invalid)


def test_seed_sets_and_updates_authorised_project_id(database_session: Session):
    with_project = {
        **DATA,
        "nbs": [{**DATA["nbs"][1], "authorised_project_id": "000001"}],
    }

    stats = apply_seed_data(database_session, SeedData.model_validate(with_project))
    assert stats["nbs created"] == 1
    nbs = database_session.exec(select(NBS).where(NBS.id_for_cid == "02")).one()
    assert nbs.authorised_project_id == "000001"

    assert (
        apply_seed_data(database_session, SeedData.model_validate(with_project)) == {}
    )

    changed = {**DATA, "nbs": [{**DATA["nbs"][1], "authorised_project_id": "000002"}]}
    stats = apply_seed_data(database_session, SeedData.model_validate(changed))
    assert stats["nbs updated"] == 1
    assert nbs.authorised_project_id == "000002"

    stats = apply_seed_data(database_session, SeedData.model_validate(DATA))
    assert stats["nbs updated"] >= 1
    assert nbs.authorised_project_id is None


@pytest.mark.parametrize("value", ["", "abc", "00001", "0000001"])
def test_invalid_authorised_project_id_is_rejected(value):
    invalid = {**DATA, "nbs": [{**DATA["nbs"][0], "authorised_project_id": value}]}
    with pytest.raises(ValidationError):
        SeedData.model_validate(invalid)
