import os
import sqlite3

import pytest
from sqlalchemy import JSON, Column, MetaData, Table

from scripts.migrate_sqlite_to_postgres import (
    _check_columns,
    _convert_value,
    migrate,
)


def test_migration_requires_explicit_empty_target_confirmation(tmp_path):
    source = tmp_path / "source.sqlite3"
    sqlite3.connect(source).close()

    with pytest.raises(RuntimeError, match="--confirm-empty-target"):
        migrate(source, "postgresql://localhost/unused", confirm_empty_target=False)


def test_migration_rejects_non_postgresql_target(tmp_path):
    source = tmp_path / "source.sqlite3"
    sqlite3.connect(source).close()

    with pytest.raises(RuntimeError, match="must be a PostgreSQL"):
        migrate(source, "sqlite:///unused.db", confirm_empty_target=True)


def test_invalid_json_values_fail_with_table_and_column_context():
    table = Table("settings", MetaData(), Column("payload", JSON))

    with pytest.raises(ValueError, match="settings.payload"):
        _convert_value("{invalid", table.c.payload)


def test_schema_check_rejects_new_required_postgres_columns():
    source_metadata = MetaData()
    source = Table("records", source_metadata, Column("id", JSON))
    target_metadata = MetaData()
    target = Table(
        "records",
        target_metadata,
        Column("id", JSON),
        Column("required_value", JSON, nullable=False),
    )

    with pytest.raises(RuntimeError, match="required_value"):
        _check_columns(source, target)


def test_migration_refuses_nonempty_postgres_database_without_modifying_it(
    db, tmp_path
):
    target_url = os.getenv("TEST_DATABASE_URL", "")
    if not target_url.startswith(("postgresql://", "postgresql+")):
        pytest.skip("requires the isolated PostgreSQL test database")

    from conftest import make_tenant
    from modules.tenants.models.tenant_model import Tenant

    tenant = make_tenant(db, name="Migration refusal preservation")
    source = tmp_path / "source.sqlite3"
    sqlite3.connect(source).close()

    with pytest.raises(RuntimeError, match="Target database is not empty"):
        migrate(source, target_url, confirm_empty_target=True)

    assert db.session.get(Tenant, tenant.id) is not None
