import gzip
import os
import sqlite3
import time
from pathlib import Path

from scripts.backup_database import main, prune_old_backups


def test_backup_main_creates_integrity_checked_compressed_sqlite_copy(tmp_path, monkeypatch, capsys):
    source = tmp_path / "source.sqlite3"
    with sqlite3.connect(source) as connection:
        connection.execute("CREATE TABLE sample (value TEXT NOT NULL)")
        connection.execute("INSERT INTO sample VALUES ('preserved')")

    backup_dir = tmp_path / "backups"
    monkeypatch.setenv("SQLALCHEMY_DATABASE_URI", f"sqlite:///{source}")
    monkeypatch.setenv("BACKUP_DIR", str(backup_dir))
    monkeypatch.setenv("BACKUP_COMPRESS", "1")
    monkeypatch.setenv("BACKUP_RETENTION_DAYS", "30")

    assert main() == 0

    backup = Path(capsys.readouterr().out.strip())
    assert backup.is_file()
    with gzip.open(backup, "rb") as stream:
        restored_file = tmp_path / "restored.sqlite3"
        restored_file.write_bytes(stream.read())
    with sqlite3.connect(restored_file) as restored:
        assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert restored.execute("SELECT value FROM sample").fetchone()[0] == "preserved"


def test_prune_old_backups_only_removes_expired_backup_files(tmp_path):
    expired = tmp_path / "dna-erp-old.sqlite3.gz"
    recent = tmp_path / "dna-erp-recent.sqlite3.gz"
    unrelated = tmp_path / "keep-this.txt"
    for path in (expired, recent, unrelated):
        path.write_text("backup")
    old_time = time.time() - 40 * 86400
    os.utime(expired, (old_time, old_time))

    prune_old_backups(tmp_path, retention_days=30)

    assert not expired.exists()
    assert recent.exists()
    assert unrelated.exists()
