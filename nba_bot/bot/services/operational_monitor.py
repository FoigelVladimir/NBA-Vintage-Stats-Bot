"""Local heartbeat and storage/queue status, without an unauthenticated network endpoint."""
import asyncio
import json
import logging
import os
import shutil
import sqlite3
import threading
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


def storage_health(database):
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro',uri=True,timeout=5)) as db:
        jobs = dict(db.execute('SELECT state,count(*) FROM sync_jobs GROUP BY state').fetchall())
        errors = db.execute('SELECT last_error,count(*) FROM sync_jobs WHERE last_error IS NOT NULL GROUP BY last_error').fetchall()
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        snapshots = []
        if 'data_snapshots' in tables:
            snapshots = db.execute('SELECT source,max(fetched_at) FROM data_snapshots WHERE accepted=1 GROUP BY source').fetchall()
            latest = db.execute('''SELECT kind,fetched_at,fresh_until,game_status,
                COALESCE(json_extract(payload,'$.value.game_date'),json_extract(payload,'$.value.date_str')),
                payload,source_version
                FROM (SELECT *,row_number() OVER(PARTITION BY data_key ORDER BY fetched_at DESC,id DESC) n
                      FROM data_snapshots WHERE accepted=1) WHERE n=1 AND kind NOT IN ('scheduler','source_pause')''').fetchall()
            pauses = db.execute("SELECT data_key,payload FROM (SELECT *,row_number() OVER(PARTITION BY data_key ORDER BY fetched_at DESC,id DESC) n FROM data_snapshots WHERE accepted=1 AND kind='source_pause') WHERE n=1").fetchall()
        else:
            latest, pauses = [], []
        oldest_pending = db.execute("SELECT min(created_at) FROM sync_jobs WHERE state='pending'").fetchone()[0]
    from bot.domain.live_health import board_activity
    protocols = {}
    for kind, fetched, fresh, phase, game_day, payload, version in latest:
        if kind == 'get_game_box_score' and version == 'stats-web-v3':
            value = json.loads(payload).get('value', {})
            protocols[str(value.get('game_id', ''))] = value
    now = datetime.now(timezone.utc)
    operations = {}
    overdue_live = 0
    recent_boards = 0
    stale_boards = 0
    current_day = datetime.now(ZoneInfo('America/New_York')).date()
    recent_day = (current_day-timedelta(days=1)).isoformat()
    for kind, fetched, fresh, phase, game_day, payload, version in latest:
        value = json.loads(payload).get('value', {})
        has_live, closed_board = board_activity(value.get('games', []), game_day, protocols) if kind == 'get_scoreboard' else (False, False)
        stamp = datetime.fromisoformat(fetched).replace(tzinfo=timezone.utc)
        row = operations.setdefault(kind, {'available_keys':0,'fresh_keys':0,'overdue_live_keys':0,'latest_accepted_at':None})
        row['available_keys'] += 1
        is_live = not closed_board and (phase == 'live' or bool(has_live)) and bool(
            game_day and game_day >= (now-timedelta(days=3)).date().isoformat())
        age = (now-stamp).total_seconds()
        from bot.services.live_policy import configured_live_policy
        policy = configured_live_policy()
        cadence = policy.scoreboard_seconds if kind == 'get_scoreboard' else policy.boxscore_seconds
        overdue = is_live and age > max(90,3*cadence)
        row['overdue_live_keys'] += int(overdue)
        overdue_live += int(overdue)
        is_fresh = closed_board or not overdue and (fresh is None or datetime.fromisoformat(fresh).replace(tzinfo=timezone.utc) >= now)
        row['fresh_keys'] += int(is_fresh)
        if kind == 'get_scoreboard' and game_day and recent_day <= game_day <= current_day.isoformat():
            recent_boards += 1
            stale_boards += int(not is_fresh)
        if row['latest_accepted_at'] is None or fetched > row['latest_accepted_at']:
            row['latest_accepted_at'] = fetched
    active_pauses = []
    for key, payload in pauses:
        value = json.loads(payload)
        remaining = (datetime.fromisoformat(value['until'])-now).total_seconds()
        if remaining > 0:
            active_pauses.append({'origin':key.removeprefix('source-pause:'),'http_status':value['status'],'remaining_seconds':round(remaining)})
    return {'jobs':jobs,'source_errors':errors,'latest_snapshots':snapshots,
            'operations':operations,'source_pauses':active_pauses,
            'local_data_available':bool(operations),'refresh_health':'degraded' if overdue_live or stale_boards or active_pauses else 'unknown' if not recent_boards else 'ready',
            'oldest_pending_age_seconds':round((now-datetime.fromisoformat(oldest_pending).replace(tzinfo=timezone.utc)).total_seconds()) if oldest_pending else None,
            'free_bytes':shutil.disk_usage(database.parent).free}


class OperationalMonitor:
    def __init__(self, worker, interval=60):
        self.worker=worker
        self.interval=interval
        self.task=None
        self.started=time.time()
        self.backup_day=None
        self.restore_week=None
        self.last_backup=None
        self.backup_error=None
        self.backup_retry_at=0.0
        self.backup_stop = threading.Event()
        self.backup_task = None
        from bot.services.process_identity import process_identity
        self.process_identity = process_identity(os.getpid())

    async def _perform_backup(self, database, directory, day):
        from scripts.backup_primary import backup, verify_restore
        try:
            result = await asyncio.to_thread(backup, database, directory,
                stop_event=self.backup_stop, reuse_existing=True, compressed=True)
            week = datetime.now(timezone.utc).strftime('%G-%V')
            if self.restore_week != week:
                if 'restore' not in result:
                    result['restore'] = await asyncio.to_thread(verify_restore, result['backup'], directory,
                        stop_event=self.backup_stop)
                self.restore_week = week
            self.last_backup = result
            self.backup_day = day
            self.backup_error = None
        except Exception as exc:
            self.backup_error = type(exc).__name__
            self.backup_retry_at = time.monotonic() + 3600
            logging.warning('Scheduled backup failed: %s', self.backup_error)

    async def run(self):
        from bot.config import BASE_DIR, config
        from bot.database.session import db_writer, get_database_file_path
        from bot.services.pilot_metrics import flush
        from bot.services.telegram_health import polling_health
        database=get_database_file_path().resolve()
        destination=BASE_DIR/'data'/'runtime-health.json'
        while True:
            try:
                await flush()
                day=datetime.now(timezone.utc).date().isoformat()
                if (config.backup_directory and self.backup_day != day
                        and time.monotonic() >= self.backup_retry_at
                        and (self.backup_task is None or self.backup_task.done())):
                    self.backup_task = asyncio.create_task(
                        self._perform_backup(database, config.backup_directory, day))
                state=await asyncio.to_thread(storage_health,database)
                state.update(pid=os.getpid(),process_identity=self.process_identity,
                    polling=polling_health.snapshot(),
                    heartbeat=datetime.now(timezone.utc).isoformat(),
                    uptime_seconds=int(time.time()-self.started),writer_running=db_writer.is_running,
                    worker_running=self.worker._running,
                    backup_configured=bool(config.backup_directory), live_experimental=True,
                    live_source_mode=config.live_source_mode, latest_backup=self.last_backup,
                    backup_error=self.backup_error)
                pending=destination.with_suffix('.tmp')
                pending.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
                pending.replace(destination)
                if state['free_bytes'] < max(5*1024**3, database.stat().st_size*2):
                    logging.warning('Database disk free space below operational threshold')
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logging.warning('Operational monitor failed: %s',type(exc).__name__)
            await asyncio.sleep(self.interval)

    def start(self):
        self.backup_stop.clear()
        self.task=asyncio.create_task(self.run())

    async def shutdown(self):
        self.backup_stop.set()
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
        if self.backup_task:
            # Backup/copy/integrity loops honor backup_stop. Join them rather
            # than cancelling to_thread and leaving an untracked writer alive.
            await asyncio.gather(self.backup_task, return_exceptions=True)
        from bot.services.pilot_metrics import flush
        try:
            await flush()
        except Exception as exc:
            logging.warning('Pilot metrics final flush failed: %s',type(exc).__name__)
