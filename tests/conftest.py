import shutil
import subprocess
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from moira.container import Container
from moira.db.database import Database, sqlalchemy_url
from moira.models import NBS, BetreiberStandort, NBSToBetreiberStandort
from tests import PROJECT_ROOT
from tests.services.settings.helper import StaticSettingsService

# Keep collection and in-process tests independent of a developer's .env.
with Container.services.settings.override(StaticSettingsService()):
    from moira.main import app as application

application_container = application.state.container


@pytest.fixture(scope="session")
def dbmate():
    executable = shutil.which("dbmate")
    if executable is None:
        pytest.fail(
            "dbmate is required for tests; see the README installation instructions"
        )
    migrations = PROJECT_ROOT / "db" / "migrations"

    def run(database: Path):
        return subprocess.run(
            [
                executable,
                "--url",
                f"sqlite:{quote(str(database.resolve()), safe='/')}",
                "--migrations-dir",
                str(migrations),
                "--no-dump-schema",
                "up",
            ],
            check=True,
            capture_output=True,
            text=True,
        )

    return run


@pytest.fixture
def settings(tmp_path) -> StaticSettingsService:
    return StaticSettingsService(
        values={
            "DATABASE_URL": f"sqlite:{quote(str(tmp_path / 'database.db'), safe='/')}",
            "AUDIT_LOG_PATH": str(tmp_path / "audit.log"),
        }
    )


@pytest.fixture
def deletion_disabled(settings: StaticSettingsService) -> None:
    """Switch off UNIT_DELETION_ENABLED; the routes read it on every request."""
    settings.set("UNIT_DELETION_ENABLED", False)


@pytest.fixture
def database(settings, dbmate):
    url = settings.get(env="DATABASE_URL")
    dbmate(Path(sqlalchemy_url(url).database))
    with Database(url=url) as database:
        yield database


# The container is shared by all tests: shut down every new Resource provider in the
# teardown below, or it keeps the state of an earlier test.
@pytest.fixture
def container(settings, database):
    try:
        with (
            application_container.reset_singletons(),
            application_container.services.settings.override(settings),
            application_container.db.database.override(database),
        ):
            yield application_container
    finally:
        application_container.db.session.shutdown()
        application_container.audit_log.shutdown()
        application_container.db.database.shutdown()
        application_container.services.security.reset()
        application_container.services.request_store.reset()
        application_container.unwire()


@pytest.fixture
def app(container):
    with TestClient(application):
        yield application


@pytest.fixture
def database_session(database, app):
    with database.session() as session:
        yield session


@pytest.fixture
def client(app):
    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()


@pytest.fixture
def nbs_access_service(app, database_session):
    with app.state.container.db.session.override(database_session):
        return app.state.container.nbs_access_service()


@pytest.fixture
def data(database_session: Session) -> dict[str, int]:
    """
    NBS 01 may use the Betreiberstandorte 01 and 02, NBS 02 only 03.
    Returns the database IDs, keyed by the id_for_cid code with a prefix.
    """
    nbs = {
        code: NBS(name=code, short_code=code, id_for_cid=code) for code in ("01", "02")
    }
    standorte = {
        code: BetreiberStandort(name=code, short_code=code, id_for_cid=code)
        for code in ("01", "02", "03")
    }
    database_session.add_all([*nbs.values(), *standorte.values()])
    database_session.commit()

    # the IDs are set by the database on commit
    ids: dict[str, int] = {}
    for code, entry in nbs.items():
        assert entry.id is not None
        ids[f"nbs_{code}"] = entry.id
    for code, standort in standorte.items():
        assert standort.id is not None
        ids[f"bs_{code}"] = standort.id

    for nbs_code, standort_code in [("01", "01"), ("01", "02"), ("02", "03")]:
        database_session.add(
            NBSToBetreiberStandort(
                nbs_id=ids[f"nbs_{nbs_code}"],
                betreiberstandort_id=ids[f"bs_{standort_code}"],
            )
        )
    database_session.commit()

    return ids


@pytest.fixture
def audit_lines(settings):
    """The lines of the audit log written so far."""
    path = Path(settings.get(env="AUDIT_LOG_PATH"))

    def read() -> list[str]:
        return path.read_text().splitlines() if path.exists() else []

    return read
