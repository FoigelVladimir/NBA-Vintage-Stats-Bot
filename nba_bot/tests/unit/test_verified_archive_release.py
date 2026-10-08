"""Atomic publication preserves operational data and provides a recoverable backup."""
import importlib.util
import sqlite3
from pathlib import Path
import pytest


@pytest.fixture
def release(monkeypatch):
    path = Path(__file__).resolve().parents[3] / 'scripts/apply_verified_archive.py'
    spec = importlib.util.spec_from_file_location('archive_release', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'TABLES', ('archive_test',))
    return module


def databases(tmp_path):
    paths = [tmp_path / name for name in ('primary.sqlite','staged.sqlite')]
    for number, path in enumerate(paths):
        with sqlite3.connect(path) as db:
            for table in ('source_assets','source_catalog','candidate_meta', 'user_preferences',
                          'data_snapshots','sync_jobs','pilot_usage_daily','players','teams','archive_test'):
                db.execute(f'CREATE TABLE {table}(id INTEGER PRIMARY KEY,value TEXT)')
                value = str(number) if table in ('archive_test','user_preferences') else 'same'
                db.execute(f'INSERT INTO {table} VALUES(1,?)', (value,))
    return paths


def test_release_and_backup_restore(release, tmp_path):
    primary, staged = databases(tmp_path)
    result = release.apply(primary, staged, tmp_path / 'backups')
    with sqlite3.connect(primary) as db:
        assert db.execute('SELECT value FROM archive_test').fetchone()[0] == '1'
        assert db.execute('SELECT value FROM user_preferences').fetchone()[0] == '0'
    with sqlite3.connect(result['backup']) as backup, sqlite3.connect(tmp_path/'restored.sqlite') as restored:
        backup.backup(restored)
        assert restored.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
        assert restored.execute('SELECT value FROM archive_test').fetchone()[0] == '0'
        assert restored.execute('SELECT value FROM user_preferences').fetchone()[0] == '0'


def test_different_source_is_rejected_before_backup(release, tmp_path):
    primary, staged = databases(tmp_path)
    with sqlite3.connect(staged) as db:
        db.execute("UPDATE source_assets SET value='unreviewed'")
    with pytest.raises(ValueError, match='Different source baseline'):
        release.apply(primary, staged, tmp_path/'backups')
    assert not (tmp_path/'backups').exists()


def test_schema_failure_rolls_back(release, tmp_path):
    primary, staged = databases(tmp_path)
    with sqlite3.connect(staged) as db:
        db.execute('ALTER TABLE archive_test ADD COLUMN unsafe TEXT')
    with pytest.raises(ValueError, match='Unreviewed schema change'):
        release.apply(primary, staged, tmp_path/'backups')
    with sqlite3.connect(primary) as db:
        assert db.execute('SELECT value FROM archive_test').fetchone()[0] == '0'
