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


def backup(database, directory, now=None):
    database = Path(database).resolve(strict=True)
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    now = now or datetime.now(timezone.utc)
    daily = directory / f'daily-{now:%Y-%m-%d}.sqlite'
    pending = directory / f'.backup-{now:%Y%m%dT%H%M%S}.partial'
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect(pending)) as target:
            source.backup(target, pages=1024, sleep=.02)
            if target.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                raise RuntimeError('backup structural verification failed')
    pending.replace(daily)
    # Keep one independent file per ISO week; do not delete old backups until verified.
    week = directory / f'weekly-{now:%G-%V}.sqlite'
    if not week.exists():
        shutil.copyfile(daily, week)
    for prefix, limit in [('daily', 7), ('weekly', 4)]:
        files = sorted(directory.glob(prefix+'-*.sqlite'), reverse=True)
        for old in files[limit:]:
            if old.resolve().parent != directory:
                raise RuntimeError('retention path escaped backup directory')
            old.unlink()
    return {'backup':str(daily), 'bytes':daily.stat().st_size,
            'off_disk_confirmed':False, 'retention_daily':7, 'retention_weekly':4}


def verify_restore(artifact, directory):
    with tempfile.TemporaryDirectory(prefix='nba-restore-', dir=directory) as temp:
        restored = Path(temp)/'restored.sqlite'
        shutil.copyfile(artifact, restored)
        with closing(sqlite3.connect(restored)) as db:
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
