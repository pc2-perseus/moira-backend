"""
Fixture data for manual testing, matching the mock users in dev/keycloak/caai-mock-realm.json.

CIDs have the form <betreiberstandort>-<nbs>-<project>:

| User            | CID(s)                         | Resulting scope                                  |
|-----------------|--------------------------------|--------------------------------------------------|
| staff-siegen    | 01-01-000000, 02-01-000000     | NBS 01 (Siegen) with Betreiberstandorte 01 + 02  |
| staff-muenster  | 01-02-000000                   | NBS 02 (Münster) with Betreiberstandort 01       |
| staff-multi     | 02-01-000000, 01-02-000000     | NBS 01 with Betreiberstandort 02; NBS 02 with 01 |
| pi-siegen       | 01-01-000001 (no staff role)   | NBS 01 (Siegen), project 000001                  |
| no-entitlements | -                              | not allowed in, no data                          |

Run with `uv run python -m moira.cli.fixture`. Running it again is safe.
"""

from argparse import Namespace
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from moira.cli import Command
from moira.models import (
    NBS,
    BetreiberStandort,
    NBSContingent,
    NBSToBetreiberStandort,
    OrgUnit,
    ResearchUnit,
    ResearchUnitToBetreiberStandort,
    Resource,
)
from moira.models.resource import ResourceType

# storage contingents are stored in bytes, the frontend shows TB
TERABYTE = 10**12


def load_fixtures(session: Session) -> None:
    # Betreiberstandorte (Tier-3 providers)
    bs_alpha = _get_or_create_betreiberstandort(
        session=session,
        id_for_cid="01",
        name="Test-Betreiber Alpha",
        short_code="ALPHA",
    )
    bs_beta = _get_or_create_betreiberstandort(
        session=session, id_for_cid="02", name="Test-Betreiber Beta", short_code="BETA"
    )

    # NBS (Tier-3 customers)
    nbs_siegen = _get_or_create_nbs(
        session=session, id_for_cid="01", name="Universität Siegen", short_code="UNI-SI"
    )
    nbs_muenster = _get_or_create_nbs(
        session=session,
        id_for_cid="02",
        name="Universität Münster",
        short_code="UNI-MS",
    )

    # which Betreiberstandorte may an NBS use?
    _link_nbs(session=session, nbs=nbs_siegen, standort=bs_alpha)
    _link_nbs(session=session, nbs=nbs_siegen, standort=bs_beta)
    _link_nbs(session=session, nbs=nbs_muenster, standort=bs_alpha)

    # org units
    si_fak = _get_or_create_org_unit(
        session=session, nbs=nbs_siegen, name="Fakultät IV", short_code="FAK-IV"
    )
    si_inst = _get_or_create_org_unit(
        session=session,
        nbs=nbs_siegen,
        name="Institut für Informatik",
        short_code="INF",
        parent=si_fak,
    )
    ms_fb = _get_or_create_org_unit(
        session=session,
        nbs=nbs_muenster,
        name="Fachbereich Physik",
        short_code="FB-PHYS",
    )
    ms_inst = _get_or_create_org_unit(
        session=session,
        nbs=nbs_muenster,
        name="Institut für Theoretische Physik",
        short_code="ITP",
        parent=ms_fb,
    )

    # research units (projects) and the Betreiberstandorte they run on
    ru_sensing = _get_or_create_research_unit(
        session=session,
        nbs=nbs_siegen,
        name="AC-SI-Computational-Sensing",
        short_code="AC-SI-CS",
        parent=si_inst,
    )
    ru_sim = _get_or_create_research_unit(
        session=session,
        nbs=nbs_siegen,
        name="AC-SI-Simulation",
        short_code="AC-SI-SIM",
        parent=si_fak,
    )
    ru_lattice = _get_or_create_research_unit(
        session=session,
        nbs=nbs_muenster,
        name="MS-Lattice-QCD",
        short_code="MS-LQCD",
        parent=ms_inst,
    )

    _link_research_unit(
        session=session, unit=ru_sensing, standort=bs_alpha, cid="01-01-000001"
    )
    _link_research_unit(
        session=session, unit=ru_sim, standort=bs_beta, cid="02-01-000002"
    )
    _link_research_unit(
        session=session, unit=ru_lattice, standort=bs_alpha, cid="01-02-000001"
    )

    # resources offered by the cluster of Betreiberstandort Alpha; contingent values are
    # stored in the base unit (e.g. core hours), unit and unit_factor only serve the display
    alpha_resources: dict[str, Resource] = {}
    for name, short_code, unit, unit_factor, type in [
        ("CPU-Core-Stunden", "CPU", "Millionen", 1_000_000, ResourceType.CUMULATIVE),
        (
            "GPU-Core-Stunden GB300",
            "GPU-GB300",
            "Tausend",
            1_000,
            ResourceType.CUMULATIVE,
        ),
        (
            "GPU-Core-Stunden GH200",
            "GPU-GH200",
            "Tausend",
            1_000,
            ResourceType.CUMULATIVE,
        ),
        (
            "Projektspeicherplatz",
            "PROJECT-STORAGE",
            "TB",
            TERABYTE,
            ResourceType.SNAPSHOT,
        ),
    ]:
        alpha_resources[short_code] = _get_or_create_resource(
            session=session,
            standort=bs_alpha,
            name=name,
            short_code=short_code,
            unit=unit,
            unit_factor=unit_factor,
            type=type,
        )

    # contingents of NBS Siegen at Betreiberstandort Alpha (values in the base unit)
    # Start yesterday so budgets are immediately available for manual testing.
    start = datetime.now(UTC).replace(
        hour=0, minute=0, second=0, microsecond=0
    ) - timedelta(days=1)
    end = datetime(2031, 12, 1, tzinfo=UTC)
    for short_code, value in [
        ("CPU", 50_000_000),  # 50 Millionen core hours
        ("GPU-GB300", 200_000),  # 200 Tausend core hours
        ("GPU-GH200", 100_000),
        ("PROJECT-STORAGE", 500 * TERABYTE),  # 500 TB, stored in bytes
    ]:
        _get_or_create_nbs_contingent(
            session=session,
            nbs=nbs_siegen,
            standort=bs_alpha,
            resource=alpha_resources[short_code],
            value=value,
            start_date=start,
            end_date=end,
        )

    session.commit()


def _get_or_create_nbs_contingent(
    session: Session,
    nbs: NBS,
    standort: BetreiberStandort,
    resource: Resource,
    value: int,
    start_date: datetime,
    end_date: datetime,
) -> NBSContingent:
    assert nbs.id is not None and standort.id is not None and resource.id is not None
    entry = session.exec(
        select(NBSContingent).where(
            NBSContingent.nbs_id == nbs.id,
            NBSContingent.betreiberstandort_id == standort.id,
            NBSContingent.resource_id == resource.id,
        )
    ).first()
    if entry is not None:
        entry.value = value
        entry.start_date = start_date
        entry.end_date = end_date
    else:
        entry = NBSContingent(
            nbs_id=nbs.id,
            betreiberstandort_id=standort.id,
            resource_id=resource.id,
            value=value,
            start_date=start_date,
            end_date=end_date,
        )
        session.add(entry)
    session.flush()
    return entry


def _get_or_create_resource(
    session: Session,
    standort: BetreiberStandort,
    name: str,
    short_code: str,
    unit: str,
    unit_factor: int,
    type: ResourceType,
) -> Resource:
    assert standort.id is not None
    entry = session.exec(
        select(Resource).where(
            Resource.betreiberstandort_id == standort.id,
            Resource.short_code == short_code,
        )
    ).first()
    if entry is None:
        entry = Resource(
            betreiberstandort_id=standort.id,
            name=name,
            short_code=short_code,
            unit=unit,
            unit_factor=unit_factor,
            type=type,
        )
        session.add(entry)
    else:
        entry.name = name
        entry.unit = unit
        entry.unit_factor = unit_factor
        entry.type = type
    session.flush()
    return entry


def _get_or_create_betreiberstandort(
    session: Session, id_for_cid: str, name: str, short_code: str
) -> BetreiberStandort:
    entry = session.exec(
        select(BetreiberStandort).where(BetreiberStandort.id_for_cid == id_for_cid)
    ).first()
    if entry is None:
        entry = BetreiberStandort(
            name=name, short_code=short_code, id_for_cid=id_for_cid
        )
        session.add(entry)
        session.flush()
    return entry


def _get_or_create_nbs(
    session: Session, id_for_cid: str, name: str, short_code: str
) -> NBS:
    entry = session.exec(select(NBS).where(NBS.id_for_cid == id_for_cid)).first()
    if entry is None:
        entry = NBS(name=name, short_code=short_code, id_for_cid=id_for_cid)
        session.add(entry)
        session.flush()
    return entry


def _link_nbs(session: Session, nbs: NBS, standort: BetreiberStandort) -> None:
    assert nbs.id is not None and standort.id is not None
    if session.get(NBSToBetreiberStandort, (nbs.id, standort.id)) is None:
        session.add(
            NBSToBetreiberStandort(nbs_id=nbs.id, betreiberstandort_id=standort.id)
        )
        session.flush()


def _get_or_create_org_unit(
    session: Session,
    nbs: NBS,
    name: str,
    short_code: str,
    parent: OrgUnit | None = None,
) -> OrgUnit:
    assert nbs.id is not None
    entry = session.exec(
        select(OrgUnit).where(
            OrgUnit.nbs_id == nbs.id, OrgUnit.short_code == short_code
        )
    ).first()
    if entry is None:
        entry = OrgUnit(
            name=name,
            short_code=short_code,
            nbs_id=nbs.id,
            parent_id=parent.id if parent else None,
        )
        session.add(entry)
        session.flush()
    return entry


def _get_or_create_research_unit(
    session: Session,
    nbs: NBS,
    name: str,
    short_code: str,
    parent: OrgUnit,
) -> ResearchUnit:
    assert nbs.id is not None
    entry = session.exec(
        select(ResearchUnit).where(
            ResearchUnit.nbs_id == nbs.id, ResearchUnit.short_code == short_code
        )
    ).first()
    if entry is None:
        entry = ResearchUnit(
            name=name,
            short_code=short_code,
            nbs_id=nbs.id,
            parent_id=parent.id,
        )
        session.add(entry)
        session.flush()
    return entry


def _link_research_unit(
    session: Session, unit: ResearchUnit, standort: BetreiberStandort, cid: str
) -> None:
    assert unit.id is not None and standort.id is not None
    if session.get(ResearchUnitToBetreiberStandort, (unit.id, standort.id)) is None:
        session.add(
            ResearchUnitToBetreiberStandort(
                research_unit_id=unit.id, betreiberstandort_id=standort.id, cid=cid
            )
        )
        session.flush()


class FixtureCommand(Command):
    description = "Load fixture data for manual testing"

    def execute(self, arguments: Namespace) -> None:
        with self.container.session_factory() as session:
            load_fixtures(session=session)
        print("Fixtures loaded.")


if __name__ == "__main__":
    FixtureCommand.main()
