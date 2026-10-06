"""Additive migration respects legacy rows and makes a consistent online backup."""
import importlib.util
from pathlib import Path
import sqlite3


def test_migration_backup_and_second_application(tmp_path):
    path = tmp_path / "legacy.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE sentinel (id INTEGER PRIMARY KEY, value TEXT)")
        db.execute("INSERT INTO sentinel VALUES (1, 'user data')")
        db.commit()
        root = Path(__file__).resolve().parents[3]
        spec = importlib.util.spec_from_file_location("local_sync_migration", root / "scripts/migrate_local_sync_storage.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.migrate(path, tmp_path / "backups")
        assert result["applied"] and result["quick_check"] == "ok"
        assert not result["missing"]
        assert db.execute("SELECT value FROM sentinel").fetchone()[0] == "user data"
        with sqlite3.connect(result["backup"]) as saved:
            assert saved.execute("SELECT value FROM sentinel").fetchone()[0] == "user data"
            assert saved.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        repeated = module.migrate(path, tmp_path / "backups")
        assert not repeated["applied"] and repeated["backup"] is None
        assert len(list((tmp_path / "backups").glob("*.sqlite"))) == 1
