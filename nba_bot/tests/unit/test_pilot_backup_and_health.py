from datetime import datetime,timezone,timedelta
import json
import sqlite3
from scripts.backup_primary import backup,verify_restore
from scripts.check_runtime_health import check


def test_backup_sees_wal_and_restores_with_bounded_retention(tmp_path):
    source=tmp_path/'source.sqlite'
    db=sqlite3.connect(source)
    db.execute('PRAGMA journal_mode=WAL')
    db.execute('CREATE TABLE players(id INTEGER PRIMARY KEY)')
    db.execute('CREATE TABLE season_archives(season_id TEXT)')
    db.execute('INSERT INTO players VALUES(42)')
    db.execute("INSERT INTO season_archives VALUES('2024-25')")
    db.commit()
    directory=tmp_path/'copies'
    for number in range(35):
        result=backup(source,directory,datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(days=number))
    assert len(list(directory.glob('daily-*.sqlite')))==7
    assert len(list(directory.glob('weekly-*.sqlite')))==4
    assert verify_restore(result['backup'],directory)==dict(integrity='ok',foreign_key_errors=0,players=1,seasons=1)
    db.close()


def test_health_rejects_stale_heartbeat_and_failed_writer(tmp_path):
    path=tmp_path/'health.json'
    state=dict(heartbeat=datetime.now(timezone.utc).isoformat(),writer_running=True,worker_running=True,free_bytes=10*1024**3)
    path.write_text(json.dumps(state))
    assert check(path)[0]
    state['writer_running']=False
    path.write_text(json.dumps(state))
    assert not check(path)[0]
    state['writer_running']=True
    state['heartbeat']=(datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat()
    path.write_text(json.dumps(state))
    assert not check(path)[0]
