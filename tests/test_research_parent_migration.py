import sqlite3

import pytest

from moira.internal.migrations.research_parent import MigrationError, migrate


@pytest.fixture
def legacy():
    connection = sqlite3.connect(":memory:")
    connection.executescript("""
        PRAGMA foreign_keys = ON;
        CREATE TABLE nbs (id INTEGER PRIMARY KEY);
        CREATE TABLE orgunit (id INTEGER PRIMARY KEY, nbs_id INTEGER NOT NULL REFERENCES nbs(id));
        CREATE TABLE betreiberstandort (id INTEGER PRIMARY KEY);
        CREATE TABLE researchunit (
            id INTEGER NOT NULL PRIMARY KEY, name VARCHAR NOT NULL, short_code VARCHAR NOT NULL,
            nbs_id INTEGER NOT NULL REFERENCES nbs(id), parent_id INTEGER REFERENCES orgunit(id)
        );
        CREATE TABLE researchunittobetreiberstandort (
            research_unit_id INTEGER NOT NULL REFERENCES researchunit(id),
            betreiberstandort_id INTEGER NOT NULL REFERENCES betreiberstandort(id),
            cid VARCHAR NOT NULL, PRIMARY KEY (research_unit_id, betreiberstandort_id)
        );
        CREATE INDEX research_name ON researchunit(name);
        CREATE TABLE audit (research_id INTEGER);
        CREATE TRIGGER research_update AFTER UPDATE ON researchunit
        BEGIN INSERT INTO audit(research_id) VALUES (NEW.id); END;
        INSERT INTO nbs VALUES (1), (2);
        INSERT INTO orgunit VALUES (11,1), (22,2);
        INSERT INTO betreiberstandort VALUES (77);
        INSERT INTO researchunit VALUES (42,'Research','R',1,11);
        INSERT INTO researchunittobetreiberstandort VALUES (42,77,'01-01-000001');
    """)
    try:
        yield connection
    finally:
        connection.close()


def test_migration_preserves_rows_links_schema_objects_and_is_idempotent(legacy):
    assert migrate(legacy)
    assert legacy.execute("SELECT * FROM researchunit").fetchall() == [
        (42, "Research", "R", 1, 11)
    ]
    assert legacy.execute(
        "SELECT * FROM researchunittobetreiberstandort"
    ).fetchall() == [(42, 77, "01-01-000001")]
    assert {
        row[2] for row in legacy.execute("PRAGMA foreign_key_list(researchunit)")
    } == {"nbs", "orgunit"}
    assert legacy.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert legacy.execute("PRAGMA foreign_key_check").fetchall() == []
    assert "research_name" in {
        row[1] for row in legacy.execute("PRAGMA index_list(researchunit)")
    }
    legacy.execute("UPDATE researchunit SET name='Updated' WHERE id=42")
    legacy.commit()
    assert legacy.execute("SELECT research_id FROM audit").fetchall() == [(42,)]
    with pytest.raises(sqlite3.IntegrityError):
        legacy.execute("INSERT INTO researchunit VALUES (43,'Invalid','I',1,NULL)")
    legacy.rollback()
    before = list(legacy.iterdump())
    assert not migrate(legacy)
    assert list(legacy.iterdump()) == before


@pytest.mark.parametrize("parent_id", [None, 999, 22])
def test_preflight_rejects_null_missing_or_cross_site_parents_without_changes(
    legacy, parent_id
):
    legacy.execute("PRAGMA foreign_keys = OFF")
    legacy.execute("UPDATE researchunit SET parent_id=? WHERE id=42", (parent_id,))
    legacy.commit()
    before = list(legacy.iterdump())
    with pytest.raises(MigrationError, match="42"):
        migrate(legacy)
    assert list(legacy.iterdump()) == before
    assert legacy.execute("PRAGMA foreign_keys").fetchone()[0] == 0


def test_verification_failure_rolls_back_table_rebuild(legacy):
    legacy.execute("PRAGMA foreign_keys = OFF")
    legacy.execute(
        "INSERT INTO researchunittobetreiberstandort VALUES (999,77,'invalid')"
    )
    legacy.commit()
    before = list(legacy.iterdump())
    with pytest.raises(MigrationError, match="Foreign-key verification failed"):
        migrate(legacy)
    assert list(legacy.iterdump()) == before
    assert not next(
        row
        for row in legacy.execute("PRAGMA table_info(researchunit)")
        if row[1] == "parent_id"
    )[3]
    assert legacy.execute("PRAGMA foreign_keys").fetchone()[0] == 0
