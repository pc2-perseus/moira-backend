"""
The migrations are the source of truth for the schema; the SQLModel definitions in
`moira/models/` are kept in sync by hand. These tests compare both and name every
table, column, unique key or foreign key that differs.
"""

import pytest
from sqlalchemy import inspect
from sqlmodel import SQLModel

import moira.models  # noqa: F401  (registers all tables on the metadata)


@pytest.fixture
def inspector(database):
    with database:
        yield inspect(database.engine)


def _unique_keys(table_name, inspector=None, table=None):
    if table is not None:
        keys = {
            frozenset(column.name for column in constraint.columns)
            for constraint in table.constraints
            if constraint.__class__.__name__ == "UniqueConstraint"
        }
        keys |= {
            frozenset(column.name for column in index.columns)
            for index in table.indexes
            if index.unique
        }
        keys |= {frozenset([column.name]) for column in table.columns if column.unique}
        return keys
    keys = {
        frozenset(constraint["column_names"])
        for constraint in inspector.get_unique_constraints(table_name)
    }
    keys |= {
        frozenset(index["column_names"])
        for index in inspector.get_indexes(table_name)
        if index["unique"]
    }
    return keys


def test_tables_match(inspector):
    migrated = set(inspector.get_table_names()) - {
        "schema_migrations"
    }  # dbmate bookkeeping
    assert migrated == set(SQLModel.metadata.tables)


@pytest.mark.parametrize("name", sorted(SQLModel.metadata.tables))
def test_columns_match(inspector, name):
    table = SQLModel.metadata.tables[name]
    migrated = {
        column["name"]: column["nullable"] for column in inspector.get_columns(name)
    }
    modelled = {column.name: column.nullable for column in table.columns}
    assert migrated == modelled


@pytest.mark.parametrize("name", sorted(SQLModel.metadata.tables))
def test_unique_keys_match(inspector, name):
    table = SQLModel.metadata.tables[name]
    primary_key = frozenset(column.name for column in table.primary_key.columns)
    migrated = _unique_keys(name, inspector=inspector) - {primary_key}
    modelled = _unique_keys(name, table=table) - {primary_key}
    assert migrated == modelled


@pytest.mark.parametrize("name", sorted(SQLModel.metadata.tables))
def test_foreign_keys_match(inspector, name):
    table = SQLModel.metadata.tables[name]
    migrated = {
        (
            tuple(key["constrained_columns"]),
            key["referred_table"],
            tuple(key["referred_columns"]),
        )
        for key in inspector.get_foreign_keys(name)
    }
    modelled = {
        (
            tuple(column.name for column in key.columns),
            key.referred_table.name,
            tuple(element.column.name for element in key.elements),
        )
        for key in table.foreign_key_constraints
    }
    assert migrated == modelled
