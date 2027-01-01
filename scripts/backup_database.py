#!/usr/bin/env python3
"""Create a timestamped, compressed backup of the configured database."""

import gzip
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def backup_sqlite(source: str, destination: Path) -> None:
    import sqlite3

    source_path = source.removeprefix("sqlite:///")
    if not os.path.isabs(source_path):
        source_path = str(Path(__file__).resolve().parent.parent / "instance" / source_path)
    source_path = os.path.abspath(source_path)
    if not os.path.exists(source_path):
        raise FileNotFoundError(f"SQLite database not found: {source_path}")

    partial = destination.with_name(destination.name + ".partial")
    try:
        with sqlite3.connect(source_path) as src, sqlite3.connect(partial) as dst:
            src.backup(dst)
            check = dst.execute("PRAGMA integrity_check").fetchone()
            if not check or check[0] != "ok":
                raise RuntimeError(f"SQLite backup integrity check failed: {check}")
        partial.replace(destination)
    finally:
        partial.unlink(missing_ok=True)


def compress_backup(source: Path) -> Path:
    destination = source.with_suffix(source.suffix + ".gz")
    partial = destination.with_name(destination.name + ".partial")
    try:
        with source.open("rb") as src, gzip.open(partial, "wb") as dst:
            shutil.copyfileobj(src, dst)
        with gzip.open(partial, "rb") as compressed:
            while compressed.read(1024 * 1024):
                pass
        partial.replace(destination)
        source.unlink()
        return destination
    finally:
        partial.unlink(missing_ok=True)


def prune_old_backups(backup_dir: Path, retention_days: int) -> None:
    cutoff = datetime.now(timezone.utc).timestamp() - retention_days * 86400
    allowed_suffixes = (".sqlite3", ".sqlite3.gz", ".sql", ".sql.gz")
    for path in backup_dir.glob("dna-erp-*"):
        if (
            path.is_file()
            and path.name.endswith(allowed_suffixes)
            and path.stat().st_mtime < cutoff
        ):
            path.unlink()


def main() -> int:
    try:
        from dotenv import load_dotenv
        load_dotenv(".env.local", override=False)
    except ImportError:
        pass
    uri = (
        os.getenv("SQLALCHEMY_DATABASE_URI")
        or os.getenv("DATABASE_URL")
        or os.getenv("DATABASE_URL_INTERNAL")
        or os.getenv("POSTGRES_URL")
        or os.getenv("POSTGRESQL_URL")
        or "sqlite:///dev.db"
    )

    backup_dir = Path(os.getenv("BACKUP_DIR", "backups"))
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")

    if uri.startswith("sqlite"):
        destination = backup_dir / f"dna-erp-{stamp}.sqlite3"
        backup_sqlite(uri, destination)
    elif uri.startswith("postgres"):
        if shutil.which("pg_dump") is None:
            raise RuntimeError("pg_dump is required for PostgreSQL backups")
        destination = backup_dir / f"dna-erp-{stamp}.sql"
        partial = destination.with_name(destination.name + ".partial")
        try:
            with partial.open("wb") as out:
                subprocess.run(
                    ["pg_dump", "--format=plain", "--no-owner", uri],
                    stdout=out,
                    check=True,
                )
            if partial.stat().st_size == 0:
                raise RuntimeError("PostgreSQL backup is empty")
            partial.replace(destination)
        finally:
            partial.unlink(missing_ok=True)
    else:
        raise RuntimeError("Unsupported database URI")

    if os.getenv("BACKUP_COMPRESS", "1").strip().lower() not in ("0", "false", "no"):
        destination = compress_backup(destination)

    retention_days = int(os.getenv("BACKUP_RETENTION_DAYS", "30"))
    if retention_days < 1:
        raise ValueError("BACKUP_RETENTION_DAYS must be at least 1")
    prune_old_backups(backup_dir, retention_days)

    print(destination)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Backup failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
