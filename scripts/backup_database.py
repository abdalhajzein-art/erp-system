#!/usr/bin/env python3
"""Create a timestamped, compressed backup of the configured database."""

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

    with sqlite3.connect(source_path) as src, sqlite3.connect(destination) as dst:
        src.backup(dst)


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
        with destination.open("wb") as out:
            subprocess.run(
                ["pg_dump", "--format=plain", "--no-owner", uri],
                stdout=out,
                check=True,
            )
    else:
        raise RuntimeError("Unsupported database URI")

    if os.getenv("BACKUP_COMPRESS", "1").strip().lower() not in ("0", "false", "no"):
        compressed = destination.with_suffix(destination.suffix + ".gz")
        subprocess.run(["gzip", "-f", str(destination)], check=True)
        destination = compressed

    print(destination)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Backup failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
