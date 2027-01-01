#!/usr/bin/env python3
"""Copy a consistent SQLite snapshot into a new, empty PostgreSQL database."""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from sqlalchemy import JSON, Integer, MetaData, create_engine, func, inspect, select, text, update
from sqlalchemy.engine import make_url

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.backup_database import backup_sqlite


IGNORED_SOURCE_TABLES = {"alembic_version"}
BATCH_SIZE = 500


def _arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="SQLite database file")
    parser.add_argument(
        "--confirm-empty-target",
        action="store_true",
        help="Confirm TARGET_DATABASE_URL points to a new, empty PostgreSQL database",
    )
    return parser.parse_args()


def _convert_value(value, target_column):
    if value is None or not isinstance(target_column.type, JSON) or not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Cannot decode JSON value for {target_column.table.name}.{target_column.name}"
        ) from exc


def _check_columns(source_table, target_table):
    source_columns = set(source_table.c.keys())
    target_columns = set(target_table.c.keys())
    missing_in_target = source_columns - target_columns
    if missing_in_target:
        raise RuntimeError(
            f"SQLite table {source_table.name} has columns absent in PostgreSQL schema: "
            f"{sorted(missing_in_target)}"
        )

    required_new_columns = [
        column.name
        for column in target_table.columns
        if column.name not in source_columns
        and not column.nullable
        and column.server_default is None
        and column.default is None
        and not (column.primary_key and column.autoincrement)
    ]
    if required_new_columns:
        raise RuntimeError(
            f"PostgreSQL table {target_table.name} requires columns absent in SQLite: "
            f"{sorted(required_new_columns)}"
        )


def _copy_table(source_conn, target_conn, source_table, target_table):
    self_references = {
        foreign_key.parent.name
        for foreign_key in target_table.foreign_keys
        if foreign_key.column.table.name == target_table.name
    }
    primary_keys = [column.name for column in target_table.primary_key.columns]
    if self_references and not primary_keys:
        raise RuntimeError(f"Cannot safely copy self-referencing table {target_table.name}")

    pending_self_references = []
    batch = []
    count = 0

    def insert_batch(rows):
        if rows:
            target_conn.execute(target_table.insert(), rows)

    for row in source_conn.execute(select(source_table)).mappings():
        values = {
            column.name: _convert_value(row[column.name], target_table.c[column.name])
            for column in source_table.columns
        }
        deferred = {name: values[name] for name in self_references if values[name] is not None}
        if deferred:
            if any(not target_table.c[name].nullable for name in deferred):
                raise RuntimeError(
                    f"Cannot defer non-null self-reference in table {target_table.name}"
                )
            identity = {name: values[name] for name in primary_keys}
            values.update({name: None for name in deferred})
            pending_self_references.append((identity, deferred))
        batch.append(values)
        count += 1
        if len(batch) >= BATCH_SIZE:
            insert_batch(batch)
            batch.clear()

    insert_batch(batch)

    for identity, deferred in pending_self_references:
        predicate = [target_table.c[name] == value for name, value in identity.items()]
        target_conn.execute(
            update(target_table).where(*predicate).values(**deferred)
        )

    return count


def _advance_sequences(connection, tables, dialect):
    for table in tables:
        for column in table.primary_key.columns:
            if not column.autoincrement or not isinstance(column.type, Integer):
                continue
            sequence = connection.execute(
                text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
                {"table_name": table.name, "column_name": column.name},
            ).scalar_one_or_none()
            if not sequence:
                continue
            max_value = connection.execute(select(func.max(column))).scalar_one()
            connection.execute(
                text(
                    "SELECT setval(CAST(:sequence AS regclass), :value, :called)"
                ),
                {
                    "sequence": sequence,
                    "value": max_value or 1,
                    "called": max_value is not None,
                },
            )


def migrate(source_path: Path, target_url: str, confirm_empty_target: bool) -> dict:
    source_path = source_path.resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"SQLite source does not exist: {source_path}")
    if not confirm_empty_target:
        raise RuntimeError("Pass --confirm-empty-target only after creating a new empty database")

    parsed_url = make_url(target_url)
    if parsed_url.get_backend_name() != "postgresql":
        raise RuntimeError("TARGET_DATABASE_URL must be a PostgreSQL connection URL")

    target_engine = create_engine(target_url, pool_pre_ping=True)
    try:
        target_inspector = inspect(target_engine)
        existing_tables = target_inspector.get_table_names(schema="public")
        existing_views = target_inspector.get_view_names(schema="public")
        if existing_tables or existing_views:
            raise RuntimeError(
                "Target database is not empty; refusing to alter it. "
                f"Found tables: {sorted(existing_tables)}, views: {sorted(existing_views)}"
            )

        with tempfile.TemporaryDirectory(prefix="erp-sqlite-migration-") as temp_dir:
            snapshot = Path(temp_dir) / "source.sqlite3"
            backup_sqlite(f"sqlite:///{source_path}", snapshot)
            source_engine = create_engine(f"sqlite:///{snapshot}")
            try:
                source_metadata = MetaData()
                source_metadata.reflect(bind=source_engine)
                source_names = set(source_metadata.tables) - IGNORED_SOURCE_TABLES
                with source_engine.connect() as source_conn:
                    integrity = source_conn.exec_driver_sql("PRAGMA integrity_check").scalar_one()
                    if integrity != "ok":
                        raise RuntimeError(f"SQLite source integrity check failed: {integrity}")
                    source_counts = {
                        name: source_conn.execute(
                            select(func.count()).select_from(source_metadata.tables[name])
                        ).scalar_one()
                        for name in sorted(source_names)
                    }

                os.environ["SQLALCHEMY_DATABASE_URI"] = target_url
                from app import app as target_app
                from extensions import db

                with target_app.app_context():
                    target_tables = db.metadata.tables
                    missing_tables = source_names - set(target_tables)
                    if missing_tables:
                        raise RuntimeError(
                            "SQLite contains tables not present in this application version: "
                            f"{sorted(missing_tables)}"
                        )

                    tables = [table for table in db.metadata.sorted_tables if table.name in source_names]
                    for table in tables:
                        _check_columns(source_metadata.tables[table.name], table)

                    target_names = set(inspect(db.engine).get_table_names(schema="public"))
                    if not set(target_tables).issubset(target_names):
                        raise RuntimeError("Application schema was not fully created in PostgreSQL")

                    target_metadata = db.metadata
                    with db.engine.begin() as target_conn, source_engine.connect() as source_conn:
                        if target_tables:
                            quoted_tables = ", ".join(
                                f"{db.engine.dialect.identifier_preparer.quote(table.name)}"
                                for table in target_metadata.sorted_tables
                            )
                            target_conn.execute(
                                text(f"TRUNCATE TABLE {quoted_tables} RESTART IDENTITY CASCADE")
                            )

                        copied_counts = {}
                        for target_table in tables:
                            copied_counts[target_table.name] = _copy_table(
                                source_conn,
                                target_conn,
                                source_metadata.tables[target_table.name],
                                target_table,
                            )

                        _advance_sequences(target_conn, tables, db.engine.dialect)

                        target_counts = {
                            name: target_conn.execute(
                                select(func.count()).select_from(target_tables[name])
                            ).scalar_one()
                            for name in sorted(source_names)
                        }
                        if source_counts != target_counts or copied_counts != source_counts:
                            raise RuntimeError(
                                f"Row-count validation failed: source={source_counts}, "
                                f"inserted={copied_counts}, target={target_counts}"
                            )

                return {"tables": len(source_names), "rows": sum(source_counts.values())}
            finally:
                source_engine.dispose()
    finally:
        target_engine.dispose()


def main() -> int:
    args = _arguments()
    target_url = os.getenv("TARGET_DATABASE_URL")
    if not target_url:
        raise RuntimeError("Set TARGET_DATABASE_URL to the new PostgreSQL database")
    result = migrate(args.source, target_url, args.confirm_empty_target)
    print(f"Migration verified: {result['tables']} tables, {result['rows']} rows")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"SQLite to PostgreSQL migration failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
