"""Consistent SQLite backup, bounded retention and isolated restore verification."""
import argparse
import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import threading
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

BACKUP_RESERVE = 5 * 1024 ** 3


def require_backup_space(directory, size):
    if shutil.disk_usage(directory).free < size + BACKUP_RESERVE:
        raise OSError("Insufficient free space for backup and database reserve")


def copy_backup_file(source, destination, stop_event=None):
    opener = gzip.open if str(source).endswith('.gz') else open
    with opener(source, 'rb') as incoming, open(destination, 'wb') as outgoing:
        while chunk := incoming.read(1024 * 1024):
            if stop_event is not None and stop_event.is_set():
                raise RuntimeError("Backup verification cancelled")
            if shutil.disk_usage(Path(destination).parent).free < BACKUP_RESERVE:
                raise OSError("Copy stopped to preserve database disk reserve")
            outgoing.write(chunk)


def gzip_facts(artifact, stop_event=None):
    """Read through the CRC trailer; gzip ISIZE wraps above 4GiB, so count bytes."""
    size = 0
    digest = hashlib.sha256()
    with gzip.open(artifact, 'rb') as stream:
        while chunk := stream.read(1024 * 1024):
            if stop_event is not None and stop_event.is_set():
                raise RuntimeError('Backup verification cancelled')
            size += len(chunk)
            digest.update(chunk)
    return {'uncompressed_bytes': size, 'uncompressed_sha256': digest.hexdigest()}


def sync_directory(directory):
    if os.name == 'posix':
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def compress_backup_file(source, destination, stop_event=None):
    """Atomically publish an exact gzip copy; the caller still owns the original."""
    source, destination = Path(source), Path(destination)
    if source.is_symlink() or destination.is_symlink():
        raise ValueError('Backup artifacts must be regular files')
    assert source.resolve() != destination.resolve()
    initial = source.stat()
    pending = destination.with_name('.gzip-' + uuid4().hex + '.partial')
    digest = hashlib.sha256()
    size = 0
    try:
        with source.open('rb') as incoming, pending.open('xb') as raw:
            with gzip.GzipFile(filename='', mode='wb', fileobj=raw, compresslevel=1, mtime=0) as outgoing:
                while chunk := incoming.read(1024 * 1024):
                    if stop_event is not None and stop_event.is_set():
                        raise RuntimeError('Backup compression cancelled')
                    if shutil.disk_usage(destination.parent).free < BACKUP_RESERVE:
                        raise OSError('Compression stopped to preserve database disk reserve')
                    outgoing.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
        facts = gzip_facts(pending, stop_event)
        if facts != {'uncompressed_bytes': size, 'uncompressed_sha256': digest.hexdigest()}:
            raise RuntimeError('Compressed backup differs from original')
        current = source.stat()
        if (current.st_ino, current.st_size, current.st_mtime_ns) != (initial.st_ino, initial.st_size, initial.st_mtime_ns):
            raise RuntimeError('Source backup changed during compression')
        if stop_event is not None and stop_event.is_set():
            raise RuntimeError('Backup compression cancelled')
        os_mode = initial.st_mode & 0o777
        pending.chmod(os_mode)
        if hasattr(os, 'chown') and os.geteuid() == 0:
            os.chown(pending, initial.st_uid, initial.st_gid)
        with pending.open('rb+') as verified:
            os.fsync(verified.fileno())
        pending.replace(destination)
        sync_directory(destination.parent)
        return {**facts, 'bytes': destination.stat().st_size}
    finally:
        pending.unlink(missing_ok=True)


def finalize_backup(daily, directory, now, compressed, stop_event, extra=None):
    """Repair weekly coverage and apply retention, including on same-day reuse."""
    plain_week = directory / f'weekly-{now:%G-%V}.sqlite'
    week = plain_week.with_suffix('.sqlite.gz') if compressed else plain_week
    other_week = plain_week if compressed else plain_week.with_suffix('.sqlite.gz')
    if not week.exists() and not other_week.exists():
        require_backup_space(directory, daily.stat().st_size)
        pending = directory / ('.weekly-' + uuid4().hex + '.partial')
        try:
            with open(daily, 'rb') as incoming, pending.open('xb') as outgoing:
                while chunk := incoming.read(1024 * 1024):
                    if stop_event is not None and stop_event.is_set():
                        raise RuntimeError('Backup copy cancelled')
                    if shutil.disk_usage(directory).free < BACKUP_RESERVE:
                        raise OSError('Copy stopped to preserve database disk reserve')
                    outgoing.write(chunk)
                outgoing.flush()
                os.fsync(outgoing.fileno())
            pending.replace(week)
            sync_directory(directory)
        finally:
            pending.unlink(missing_ok=True)
    for prefix, limit in [('daily', 7), ('weekly', 4)]:
        files = list(directory.glob(prefix+'-*.sqlite')) + list(directory.glob(prefix+'-*.sqlite.gz'))
        labels = sorted({p.name.removesuffix('.gz').removesuffix('.sqlite') for p in files}, reverse=True)
        for old in files:
            if old.name.removesuffix('.gz').removesuffix('.sqlite') not in labels[:limit]:
                if old.is_symlink() or old.resolve().parent != directory:
                    raise RuntimeError('retention path escaped backup directory')
                old.unlink()
    return {'backup': str(daily), 'bytes': daily.stat().st_size,
            'compression': 'gzip' if compressed else 'none', 'off_disk_confirmed': False,
            'retention_daily': 7, 'retention_weekly': 4, **(extra or {})}


def backup(database, directory, now=None, *, stop_event: threading.Event | None = None,
           reuse_existing=False, compressed=False):
    database = Path(database).resolve(strict=True)
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    now = now or datetime.now(timezone.utc)
    plain_daily = directory / f'daily-{now:%Y-%m-%d}.sqlite'
    daily = plain_daily.with_suffix('.sqlite.gz') if compressed else plain_daily
    if reuse_existing and compressed and daily.exists():
        restored = verify_restore(daily, directory, stop_event=stop_event)
        return finalize_backup(daily, directory, now, compressed, stop_event,
                               {'reused': True, 'restore': restored})
    if reuse_existing and compressed and plain_daily.exists():
        with closing(sqlite3.connect(plain_daily.as_uri()+'?mode=ro', uri=True)) as existing:
            existing.set_progress_handler(lambda: int(stop_event is not None and stop_event.is_set()), 10000)
            if existing.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                raise RuntimeError('Existing daily backup is invalid')
        facts = compress_backup_file(plain_daily, daily, stop_event)
        plain_daily.unlink()  # Only after byte-for-byte verification of the archive.
        return finalize_backup(daily, directory, now, compressed, stop_event,
                               {**facts, 'reused': True})
    if reuse_existing and daily.exists():
        with closing(sqlite3.connect(daily.as_uri()+'?mode=ro', uri=True)) as existing:
            existing.set_progress_handler(
                lambda: int(stop_event is not None and stop_event.is_set()), 10000)
            if existing.execute('PRAGMA quick_check').fetchall() == [('ok',)]:
                return finalize_backup(daily, directory, now, compressed, stop_event,
                                       {'reused': True})
    pending = directory / f'.backup-{now:%Y%m%dT%H%M%S}-{uuid4().hex}.partial'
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
        if compressed:
            compress_backup_file(pending, daily, stop_event)
        else:
            pending.replace(daily)
    finally:
        # Only this attempt's temporary artifacts; completed backups are retained.
        for suffix in ('', '-journal', '-wal', '-shm'):
            pending.with_name(pending.name + suffix).unlink(missing_ok=True)
    return finalize_backup(daily, directory, now, compressed, stop_event)


def verify_restore(artifact, directory, *, stop_event: threading.Event | None = None):
    facts = gzip_facts(artifact, stop_event) if str(artifact).endswith('.gz') else {}
    require_backup_space(Path(directory), facts.get('uncompressed_bytes', Path(artifact).stat().st_size))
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
    p.add_argument('--compress',action='store_true',help='Store verified gzip archives instead of raw SQLite files')
    p.add_argument('--output',type=Path)
    a=p.parse_args()
    result=backup(a.database,a.directory,compressed=a.compress)
    if a.verify_restore:
        result['restore']=verify_restore(result['backup'],a.directory)
    if a.output:
        a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result))
