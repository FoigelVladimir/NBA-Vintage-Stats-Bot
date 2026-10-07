"""Local heartbeat and storage/queue status, without an unauthenticated network endpoint."""
import asyncio
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import shutil
import sqlite3
import time
from contextlib import closing


def storage_health(database):
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro',uri=True,timeout=5)) as db:
        jobs = dict(db.execute('SELECT state,count(*) FROM sync_jobs GROUP BY state').fetchall())
        errors = db.execute('SELECT last_error,count(*) FROM sync_jobs WHERE last_error IS NOT NULL GROUP BY last_error').fetchall()
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        snapshots = []
        if 'data_snapshots' in tables:
            snapshots = db.execute('SELECT source,max(fetched_at) FROM data_snapshots WHERE accepted=1 GROUP BY source').fetchall()
    return {'jobs':jobs,'source_errors':errors,'latest_snapshots':snapshots,
            'free_bytes':shutil.disk_usage(database.parent).free}


class OperationalMonitor:
    def __init__(self, worker, interval=60):
        self.worker=worker
        self.interval=interval
        self.task=None
        self.started=time.time()
        self.backup_day=None

    async def run(self):
        from bot.config import config, BASE_DIR
        from bot.database.session import get_database_file_path, db_writer
        from bot.services.pilot_metrics import flush
        database=get_database_file_path().resolve()
        destination=BASE_DIR/'data'/'runtime-health.json'
        while True:
            try:
                await flush()
                day=datetime.now(timezone.utc).date().isoformat()
                if config.backup_directory and self.backup_day != day:
                    from scripts.backup_primary import backup
                    await asyncio.to_thread(backup,database,config.backup_directory)
                    self.backup_day=day
                state=await asyncio.to_thread(storage_health,database)
                state.update(pid=os.getpid(),heartbeat=datetime.now(timezone.utc).isoformat(),
                    uptime_seconds=int(time.time()-self.started),writer_running=db_writer.is_running,
                    worker_running=self.worker._running,
                    backup_configured=bool(config.backup_directory), live_experimental=True)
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
        self.task=asyncio.create_task(self.run())

    async def shutdown(self):
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
        from bot.services.pilot_metrics import flush
        try:
            await flush()
        except Exception as exc:
            logging.warning('Pilot metrics final flush failed: %s',type(exc).__name__)
