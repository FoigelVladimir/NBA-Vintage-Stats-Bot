"""Import explicit dated career events. Never infer retirement from missing roster rows."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlparse


def permits(prior,event,prior_comeback=False):
    if prior is None:
        return True
    if event['status']=='unknown':
        return prior['status']=='unknown'
    if prior['status']=='unknown':
        # The time of an unsuccessful check is not a contradictory career event.
        return True
    if prior['status']=='retired':
        return (event['status']=='retired' and event['effective_at']>=prior['effective_at']) or (
            event['status']=='active' and event.get('event_type')=='comeback' and event['effective_at']>prior['effective_at'])
    if event['status']=='retired':
        return not prior_comeback or event['effective_at']>=prior['effective_at']
    return event['effective_at']>=prior['effective_at']


def apply(database,source):
    raw=Path(source).read_bytes();data=json.loads(raw)
    digest=hashlib.sha256(raw).hexdigest();stamp=datetime.now(timezone.utc).isoformat()
    db=sqlite3.connect(database);db.row_factory=sqlite3.Row
    try:
        db.execute('''CREATE TABLE IF NOT EXISTS player_status_evidence(player_id INTEGER PRIMARY KEY,
            status VARCHAR(20) NOT NULL,effective_at VARCHAR(30) NOT NULL,source_url VARCHAR(500) NOT NULL,
            source_sha256 VARCHAR(64) NOT NULL,fetched_at VARCHAR(30) NOT NULL)''')
        db.execute('''CREATE TABLE IF NOT EXISTS data_snapshots(id INTEGER PRIMARY KEY,data_key VARCHAR(300) NOT NULL,
            kind VARCHAR(50) NOT NULL,payload JSON NOT NULL,source VARCHAR(300) NOT NULL,source_version VARCHAR(100) NOT NULL,
            source_family VARCHAR(100) NOT NULL,content_sha256 VARCHAR(64) NOT NULL,fetched_at DATETIME NOT NULL,
            fresh_until DATETIME,coverage_status VARCHAR(20) NOT NULL,verification_status VARCHAR(40) NOT NULL,
            known_fields JSON NOT NULL,accepted BOOLEAN NOT NULL,rejection_reason VARCHAR(200),game_status VARCHAR(20))''')
        for event in data['events']:
            if event['status'] not in ('retired','active','free_agent','unknown'):raise ValueError('invalid status')
            host=urlparse(event['source_url']).hostname or ''
            if host!='nba.com' and not host.endswith('.nba.com'):raise ValueError('official NBA source required')
            effective=datetime.fromisoformat(event['effective_at']).date()
            if effective>datetime.now(timezone.utc).date():raise ValueError('future event cannot change current status')
            player=db.execute('SELECT full_name FROM players WHERE id=?',(event['player_id'],)).fetchone()
            if not player or player[0]!=event['player_name']:raise ValueError('identity mismatch')
            prior=db.execute('SELECT * FROM player_status_evidence WHERE player_id=?',(event['player_id'],)).fetchone()
            prior_comeback=False
            if prior:
                for proof in db.execute("SELECT payload FROM data_snapshots WHERE kind='player_status_event' AND accepted=1 AND content_sha256=?",(prior['source_sha256'],)):
                    old=json.loads(proof['payload'])['event']
                    if old['player_id']==event['player_id'] and old.get('event_type')=='comeback':prior_comeback=True
            accepted=permits(prior,event,prior_comeback)
            if accepted:
                fetched=prior['fetched_at'] if prior and prior['source_sha256']==digest and prior['status']==event['status'] else stamp
                db.execute('''INSERT INTO player_status_evidence VALUES(?,?,?,?,?,?) ON CONFLICT(player_id)
                    DO UPDATE SET status=excluded.status,effective_at=excluded.effective_at,source_url=excluded.source_url,
                    source_sha256=excluded.source_sha256,fetched_at=excluded.fetched_at''',
                    (event['player_id'],event['status'],event['effective_at'],event['source_url'],digest,fetched))
            key=f"player_status_event::{event['player_id']}::{event['effective_at']}::{event['status']}::{event.get('event_type','event')}"
            if not db.execute('SELECT id FROM data_snapshots WHERE data_key=? AND content_sha256=?',(key,digest)).fetchone():
                payload=json.dumps({'event':event,'raw_document_utf8':raw.decode('utf-8')},ensure_ascii=False)
                db.execute('''INSERT INTO data_snapshots(data_key,kind,payload,source,source_version,source_family,content_sha256,
                    fetched_at,coverage_status,verification_status,known_fields,accepted,rejection_reason)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (key,'player_status_event',payload,event['source_url'],'explicit-nba-event-v1','nba',digest,
                     stamp,'complete','identity_verified',json.dumps(['event']),int(accepted),None if accepted else 'Status precedence or event chronology conflict'))
        for pid,status in db.execute('SELECT player_id,status FROM player_status_evidence').fetchall():
            active=0 if status in ('retired','historical','never_played_nba') else 1 if status in ('active','free_agent') else None
            db.execute('UPDATE players SET is_active=? WHERE id=?',(active,pid))
        db.commit()
        return {'events':len(data['events']),'source_sha256':digest}
    except Exception:
        db.rollback();raise
    finally:db.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--database',type=Path,required=True);p.add_argument('--source',type=Path,required=True)
    a=p.parse_args();print(json.dumps(apply(a.database,a.source)))
