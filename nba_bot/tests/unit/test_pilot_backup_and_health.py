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


def test_process_health_is_distinct_from_refresh_health(tmp_path):
    path = tmp_path/'health.json'
    state = dict(heartbeat=datetime.now(timezone.utc).isoformat(), writer_running=True,
        worker_running=True, free_bytes=10*1024**3, refresh_health='degraded')
    path.write_text(json.dumps(state))
    assert check(path)[0]
    assert not check(path, require_refresh=True)[0]


def test_source_health_rejects_expired_current_board_but_not_old_live_day(tmp_path):
    from bot.services.operational_monitor import storage_health
    path = tmp_path/'source.sqlite'
    now = datetime.now(timezone.utc)
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE sync_jobs(state TEXT,last_error TEXT,created_at TEXT)')
        db.execute('CREATE TABLE data_snapshots(id INTEGER PRIMARY KEY,source TEXT,fetched_at TEXT,accepted INTEGER,data_key TEXT,kind TEXT,payload TEXT,fresh_until TEXT,game_status TEXT)')
        payload = {'value':{'date_str':now.date().isoformat(), 'games':[]}}
        db.execute('INSERT INTO data_snapshots VALUES(1,?,?,?,?,?,?,?,?)', ('nba',
            (now-timedelta(minutes=5)).isoformat(),1,'board','get_scoreboard',json.dumps(payload),
            (now-timedelta(minutes=4)).isoformat(),None))
    state = storage_health(path)
    assert state['local_data_available'] and state['refresh_health'] == 'degraded'
    with sqlite3.connect(path) as db:
        payload['value']['date_str'] = (now-timedelta(days=4)).date().isoformat()
        payload['value']['games'] = [{'status':'live'}]
        db.execute('UPDATE data_snapshots SET payload=?,game_status=?', (json.dumps(payload),'live'))
    state = storage_health(path)
    assert state['refresh_health'] == 'unknown'
    assert state['operations']['get_scoreboard']['overdue_live_keys'] == 0
