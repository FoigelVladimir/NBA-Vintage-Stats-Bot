"""Publish tested identities/coverage, preserving Friend SQL runtime and preferences.

Requires stopped polling. A consistent backup is verified before the transaction.
"""
import argparse
from contextlib import closing
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sqlite3


def fingerprint(db,table,schema='main'):
    h=hashlib.sha256()
    for row in db.execute(f'SELECT * FROM {schema}."{table}" ORDER BY rowid'):
        h.update(json.dumps(row,ensure_ascii=False,default=str).encode())
    return h.hexdigest()


def apply(primary,staged,backups):
    primary=Path(primary).resolve(strict=True);staged=Path(staged).resolve(strict=True)
    if primary==staged:raise ValueError('distinct databases required')
    backups=Path(backups).resolve();backups.mkdir(parents=True,exist_ok=True)
    artifact=backups/f'primary-before-friend-corrections-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.sqlite'
    protected=['user_preferences','teams','data_snapshots','sync_jobs','pilot_usage_daily',
               'player_game_log_records','live_player_games','live_player_seasons','current_team_metadata_evidence']
    with closing(sqlite3.connect(primary)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('ATTACH DATABASE ? AS staged',(str(staged),))
        for schema in ['main','staged']:
            if db.execute(f'PRAGMA {schema}.quick_check').fetchall()!=[('ok',)]:raise ValueError('integrity failed')
        for table in ['source_assets','source_catalog','candidate_meta']:
            if fingerprint(db,table)!=fingerprint(db,table,'staged'):raise ValueError('source baseline changed')
        protected=[t for t in protected if db.execute('SELECT 1 FROM sqlite_master WHERE name=?',(t,)).fetchone()]
        before={t:fingerprint(db,t) for t in protected}
        # Never publish deletions/rewrites of existing participant facts.
        if db.execute('SELECT 1 FROM (SELECT * FROM main.team_season_appearances EXCEPT SELECT * FROM staged.team_season_appearances) LIMIT 1').fetchone():raise ValueError('existing participant changed')
        if db.execute("SELECT 1 FROM (SELECT * FROM staged.team_season_appearances EXCEPT SELECT * FROM main.team_season_appearances) WHERE source_version!='historical_identity_v1' OR source_version IS NULL LIMIT 1").fetchone():raise ValueError('unverified participant addition')
        if db.execute('SELECT 1 FROM staged.players p LEFT JOIN main.players old ON old.id=p.id LEFT JOIN staged.archive_player_identity identity ON identity.internal_id=p.id WHERE old.id IS NULL AND (identity.internal_id IS NULL OR identity.full_name!=p.full_name) LIMIT 1').fetchone():raise ValueError('unverified catalog addition')
        with closing(sqlite3.connect(artifact)) as saved:
            db.backup(saved)
            if saved.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:raise ValueError('backup failed')
        db.execute('BEGIN IMMEDIATE')
        for table in ['archive_player_identity','archive_roster_coverage','player_status_evidence']:
            sql=db.execute('SELECT sql FROM staged.sqlite_master WHERE name=? AND type="table"',(table,)).fetchone()
            if not sql:raise ValueError('missing verified table')
            current=db.execute('SELECT sql FROM main.sqlite_master WHERE name=? AND type="table"',(table,)).fetchone()
            if not current:db.execute(sql[0])
            elif current[0]!=sql[0]:raise ValueError('incompatible schema')
            db.execute(f'DELETE FROM main."{table}"');db.execute(f'INSERT INTO main."{table}" SELECT * FROM staged."{table}"')
        for row in db.execute('SELECT internal_id FROM archive_player_identity').fetchall():
            pid=row[0]
            if pid>=0:raise ValueError('internal ID must be negative')
            db.execute('INSERT OR IGNORE INTO main.players SELECT * FROM staged.players WHERE id=?',(pid,))
        # Existing player metadata remains intact; only verified career events change status.
        for pid,status in db.execute('SELECT player_id,status FROM player_status_evidence').fetchall():
            names=db.execute('SELECT full_name FROM main.players WHERE id=? UNION ALL SELECT full_name FROM staged.players WHERE id=?',(pid,pid)).fetchall()
            if len(names)!=2 or names[0]!=names[1]:raise ValueError('status identity mismatch')
            active=0 if status=='retired' else 1 if status in ('active','free_agent') else None
            db.execute('UPDATE main.players SET is_active=? WHERE id=?',(active,pid))
        db.execute('INSERT OR IGNORE INTO main.team_season_appearances SELECT * FROM staged.team_season_appearances')
        for table,h in before.items():
            if fingerprint(db,table)!=h:raise ValueError('protected runtime data changed')
        if db.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('foreign key failure')
        db.commit()
        counts={t:db.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0] for t in ['players','team_season_appearances','archive_player_identity']}
    return {'backup':str(artifact),'protected_tables':protected,'counts':counts}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['primary','staged','backups']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--output',type=Path)
    a=p.parse_args();result=apply(a.primary,a.staged,a.backups)
    if a.output:a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result))
