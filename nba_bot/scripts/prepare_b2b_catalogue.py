"""Recover missing historical catalogue identities; current status remains unknown."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bot.database.schema_migrations import migrate_unknown_values


def prepare(database):
    db=sqlite3.connect(database)
    db.row_factory=sqlite3.Row
    migrate_unknown_values(db.execute)
    db.execute('CREATE TABLE IF NOT EXISTS archive_catalogue_evidence (player_id INTEGER NOT NULL,field TEXT NOT NULL,source_file TEXT NOT NULL,source_sha256 TEXT NOT NULL,source_row INTEGER NOT NULL,rule TEXT NOT NULL,PRIMARY KEY(player_id,field))')
    missing=list(db.execute('SELECT DISTINCT a.player_id,a.player_name FROM team_season_appearances a LEFT JOIN players p ON p.id=a.player_id WHERE p.id IS NULL'))
    count=0
    for item in missing:
        names={r[0] for r in db.execute('SELECT DISTINCT player_name FROM team_season_appearances WHERE player_id=?',(item['player_id'],))}
        if len(names)!=1:
            continue
        source=db.execute('SELECT source_file,source_sha256,source_row FROM candidate_game_player_observation WHERE player_id=? AND player_name=? LIMIT 1',(str(item['player_id']),item['player_name'])).fetchone()
        if source is None:
            continue
        first, _, last=item['player_name'].partition(' ')
        db.execute('INSERT INTO players(id,full_name,first_name,last_name,is_active) VALUES(?,?,?,?,NULL)',(item['player_id'],item['player_name'],first,last))
        for field in ('full_name','first_name','last_name'):
            db.execute('INSERT OR IGNORE INTO archive_catalogue_evidence VALUES(?,?,?,?,?,?)',
                (item['player_id'],field,*source,'exact game person ID/name; lexical first/last display split; activity and current team unknown'))
        count+=1
    db.commit()
    if db.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Foreign key violations')
    db.close()
    return count


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--database',type=Path,required=True)
    print(json.dumps({'added':prepare(p.parse_args().database)}))
