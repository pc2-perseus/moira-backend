"""Require research parents in an existing SQLite database, preserving IDs and links."""

import argparse
import os
import sqlite3
from pathlib import Path

from sqlalchemy.engine import make_url


class MigrationError(ValueError):
    pass


def migrate(connection: sqlite3.Connection) -> bool:
    if connection.in_transaction:
        raise MigrationError("Run the migration outside an existing transaction")
    foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()[0]
    connection.execute("PRAGMA foreign_keys = OFF")
    try:
        connection.execute("BEGIN IMMEDIATE")
        columns = connection.execute("PRAGMA table_info(researchunit)").fetchall()
        if {column[1] for column in columns} != {
            "id",
            "name",
            "short_code",
            "nbs_id",
            "parent_id",
        }:
            raise MigrationError(
                "Expected the existing researchunit schema; no changes were made"
            )
        invalid = connection.execute(
            "SELECT r.id FROM researchunit r LEFT JOIN orgunit o ON o.id = r.parent_id "
            "WHERE r.parent_id IS NULL OR o.id IS NULL OR o.nbs_id <> r.nbs_id ORDER BY r.id"
        ).fetchall()
        if invalid:
            raise MigrationError(
                "Research units need valid same-NBS parents before migration: "
                + ", ".join(str(row[0]) for row in invalid)
            )
        if next(column for column in columns if column[1] == "parent_id")[3]:
            connection.commit()
            return False

        schema = connection.execute(
            "SELECT sql FROM sqlite_master WHERE tbl_name = 'researchunit' "
            "AND type IN ('index', 'trigger') AND sql IS NOT NULL"
        ).fetchall()
        connection.execute(
            "CREATE TABLE researchunit_new ("
            "id INTEGER NOT NULL PRIMARY KEY, name VARCHAR NOT NULL, short_code VARCHAR NOT NULL, "
            "nbs_id INTEGER NOT NULL REFERENCES nbs(id), parent_id INTEGER NOT NULL REFERENCES orgunit(id))"
        )
        connection.execute(
            "INSERT INTO researchunit_new (id, name, short_code, nbs_id, parent_id) "
            "SELECT id, name, short_code, nbs_id, parent_id FROM researchunit"
        )
        connection.execute("DROP TABLE researchunit")
        connection.execute("ALTER TABLE researchunit_new RENAME TO researchunit")
        for (statement,) in schema:
            connection.execute(statement)
        for table in ["researchunit", "researchunittobetreiberstandort"]:
            if connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                (table,),
            ).fetchone():
                violations = connection.execute(
                    f"PRAGMA foreign_key_check({table})"
                ).fetchall()
                if violations:
                    raise MigrationError(
                        f"Foreign-key verification failed for {table}: {violations}"
                    )
        connection.commit()
        return True
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.execute(f"PRAGMA foreign_keys = {foreign_keys}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", "sqlite:///database.db"),
    )
    args = parser.parse_args()
    url = make_url(args.database_url)
    if (
        url.get_backend_name() != "sqlite"
        or not url.database
        or url.database == ":memory:"
    ):
        parser.error("This migration requires a file-based SQLite database")
    path = Path(url.database).resolve()
    try:
        connection = sqlite3.connect(f"{path.as_uri()}?mode=rw", uri=True)
        try:
            changed = migrate(connection)
        finally:
            connection.close()
    except (MigrationError, sqlite3.Error) as error:
        parser.exit(1, f"Migration failed: {error}\n")
    print(
        "Research parents are now required."
        if changed
        else "Research parents are already required."
    )


if __name__ == "__main__":
    main()
