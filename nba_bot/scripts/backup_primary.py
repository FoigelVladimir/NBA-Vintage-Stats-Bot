"""Consistent SQLite backup, bounded retention and isolated restore verification."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import shutil
import threading
import time


BACKUP_RESERVE = 1024 ** 3


def require_backup_space(directory, size):
    if shutil.disk_usage(directory).free < size + BACKUP_RESERVE:
        raise OSError("Insufficient free space for backup and database reserve")


def copy_backup_file(source, destination, stop_event=None):
    with open(source, 'rb') as incoming, open(destination, 'wb') as outgoing:
        while chunk := incoming.read(1024 * 1024):
            if stop_event is not None and stop_event.is_set():
                raise RuntimeError("Backup verification cancelled")
            if shutil.disk_usage(Path(destination).parent).free < BACKUP_RESERVE:
                raise OSError("Copy stopped to preserve database disk reserve")
            outgoing.write(chunk)


def backup(database, directory, now=None, *, stop_event: threading.Event | None = None,
           reuse_existing=False):
    database = Path(database).resolve(strict=True)
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    now = now or datetime.now(timezone.utc)
    daily = directory / f'daily-{now:%Y-%m-%d}.sqlite'
    if reuse_existing and daily.exists():
        with closing(sqlite3.connect(daily.as_uri()+'?mode=ro', uri=True)) as existing:
            existing.set_progress_handler(
                lambda: int(stop_event is not None and stop_event.is_set()), 10000)
            if existing.execute('PRAGMA quick_check').fetchall() == [('ok',)]:
                return {'backup':str(daily), 'bytes':daily.stat().st_size,
                    'off_disk_confirmed':False, 'retention_daily':7, 'retention_weekly':4,
                    'reused':True}
    pending = directory / f'.backup-{now:%Y%m%dT%H%M%S}.partial'
    require_backup_space(directory, database.stat().st_size)
    started = time.monotonic()
    def progress(status, remaining, total):
        if stop_event is not None and stop_event.is_set():
            raise RuntimeError("Backup cancelled")
        if time.monotonic() - started > 600:
            raise TimeoutError("Backup exceeded bounded duration")
        if shutil.disk_usage(directory).free < BACKUP_RESERVE:
            raise OSError("Backup stopped to preserve database disk reserve")
    try:
        with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as source:
            # Pin a read snapshot: concurrent LIVE writes must not restart copying.
            source.execute('BEGIN')
            source.execute('SELECT count(*) FROM sqlite_master').fetchone()
            with closing(sqlite3.connect(pending)) as target:
                target.set_progress_handler(
                    lambda: int(stop_event is not None and stop_event.is_set()), 10000)
                source.backup(target, pages=1024, sleep=.02, progress=progress)
                if target.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                    raise RuntimeError('backup structural verification failed')
        if stop_event is not None and stop_event.is_set():
            raise RuntimeError("Backup cancelled")
        pending.replace(daily)
    finally:
        # Only this attempt's temporary artifacts; completed backups are retained.
        for suffix in ('', '-journal', '-wal', '-shm'):
            pending.with_name(pending.name + suffix).unlink(missing_ok=True)
    # Keep one independent file per ISO week; do not delete old backups until verified.
    week = directory / f'weekly-{now:%G-%V}.sqlite'
    if not week.exists():
        require_backup_space(directory, daily.stat().st_size)
        weekly_pending = pending.with_name(pending.stem + '-weekly.partial')
        try:
            copy_backup_file(daily, weekly_pending, stop_event)
            weekly_pending.replace(week)
        finally:
            weekly_pending.unlink(missing_ok=True)
    for prefix, limit in [('daily', 7), ('weekly', 4)]:
        files = sorted(directory.glob(prefix+'-*.sqlite'), reverse=True)
        for old in files[limit:]:
            if old.resolve().parent != directory:
                raise RuntimeError('retention path escaped backup directory')
            old.unlink()
    return {'backup':str(daily), 'bytes':daily.stat().st_size,
            'off_disk_confirmed':False, 'retention_daily':7, 'retention_weekly':4}


def verify_restore(artifact, directory, *, stop_event: threading.Event | None = None):
    require_backup_space(Path(directory), Path(artifact).stat().st_size)
    with tempfile.TemporaryDirectory(prefix='nba-restore-', dir=directory) as temp:
        restored = Path(temp)/'restored.sqlite'
        copy_backup_file(artifact, restored, stop_event)
        with closing(sqlite3.connect(restored)) as db:
            db.set_progress_handler(lambda: int(stop_event is not None and stop_event.is_set()), 10000)
            integrity = db.execute('PRAGMA integrity_check').fetchall()
            foreign = db.execute('PRAGMA foreign_key_check').fetchall()
            catalogue = db.execute('SELECT count(*) FROM players').fetchone()[0]
            seasons = db.execute('SELECT count(*) FROM season_archives').fetchone()[0]
        if integrity != [('ok',)] or foreign or not catalogue or not seasons:
            raise RuntimeError('isolated restore verification failed')
        return {'integrity':'ok','foreign_key_errors':0,'players':catalogue,'seasons':seasons}


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--database',type=Path,required=True)
    p.add_argument('--directory',type=Path,required=True)
    p.add_argument('--verify-restore',action='store_true')
    p.add_argument('--output',type=Path)
    a=p.parse_args()
    result=backup(a.database,a.directory)
    if a.verify_restore:
        result['restore']=verify_restore(result['backup'],a.directory)
    if a.output:
        a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result))
