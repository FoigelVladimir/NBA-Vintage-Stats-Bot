"""Idempotent internal identities and participation coverage from accepted archives.

Negative internal IDs are not NBA IDs. No network requests are made.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3


def materialize(database):
    db = sqlite3.connect(database)
    db.row_factory = sqlite3.Row
    stamp = datetime.now(timezone.utc).isoformat()
    db.executescript('''
    CREATE TABLE IF NOT EXISTS archive_player_identity(
      source_key TEXT PRIMARY KEY, internal_id INTEGER UNIQUE NOT NULL,
      bref_player_id TEXT, official_nba_id INTEGER, full_name TEXT NOT NULL,
      source_file TEXT NOT NULL, source_sha256 TEXT NOT NULL,
      fetched_at TEXT NOT NULL, transformation TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS ix_archive_identity_bref ON archive_player_identity(bref_player_id);
    CREATE TABLE IF NOT EXISTS archive_roster_coverage(
      season TEXT, team_id INTEGER, source_rows INTEGER, imported_rows INTEGER,
      source_file TEXT, source_sha256 TEXT, checked_at TEXT,
      PRIMARY KEY(season,team_id));
    ''')
    mapped = {r['bref_player_id']: r['nba_person_id'] for r in db.execute(
        "SELECT * FROM archive_player_id_crosswalk WHERE mapping_status='unique_name_candidate'")}
    identities = {}
    entries = [dict(r) for r in db.execute("SELECT * FROM candidate_player_season_stats WHERE league IN ('NBA','BAA') ORDER BY season_end_year DESC")]
    drafts = [dict(r) for r in db.execute("SELECT * FROM candidate_draft_pick WHERE league IN ('NBA','BAA')")]
    for r in entries + drafts:
        bref = r['bref_player_id']
        key = bref or f"draft:{r['season_end_year']}:{r['observation_id']}"
        if key in identities:
            continue
        if bref in mapped:
            identities[key] = mapped[bref]
            continue
        pid = -int.from_bytes(hashlib.sha256(key.encode()).digest()[:6], 'big')
        existing = db.execute('SELECT source_key FROM archive_player_identity WHERE internal_id=?', (pid,)).fetchone()
        if existing and existing[0] != key:
            raise ValueError('internal identity collision')
        name = r['player_name']
        first, _, last = name.partition(' ')
        db.execute('INSERT OR IGNORE INTO archive_player_identity VALUES(?,?,?,?,?,?,?,?,?)',
            (key,pid,bref,None,name,r['source_file'],r['source_sha256'],stamp,'source-qualified identity; negative ID never sent to NBA'))
        # Historical status is unknown: absence of an NBA career is not retirement.
        db.execute('INSERT OR IGNORE INTO players(id,full_name,first_name,last_name,is_active,position,college) VALUES(?,?,?,?,NULL,?,?)',
            (pid,name,first,last,r.get('position'),r.get('college_or_affiliation')))
        identities[key] = pid
    teams = {(r['season'],r['team_tricode']):dict(r) for r in db.execute('SELECT * FROM archive_team_season_identity')}
    expected = {}
    for r in entries:
        tri = r['team_code'] or ''
        if tri == 'TOT' or tri.endswith('TM') or not r['games']:
            continue
        year = r['season_end_year']; season = f'{year-1}-{year%100:02d}'
        team = teams.get((season,tri))
        if not team:
            continue
        key = (season,team['team_id'])
        info = expected.setdefault(key, {'players':set(),'file':r['source_file'],'hash':r['source_sha256']})
        pid = identities[r['bref_player_id']]
        info['players'].add(pid)
        db.execute('''INSERT INTO team_season_appearances(season,season_type,team_id,team_name,team_tri,
            player_id,player_name,games_played,points,fgm,fga,ftm,fta,source,source_version,fetched_at,coverage_status)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(season,season_type,team_id,player_id) DO NOTHING''',
            (season,'Regular Season',team['team_id'],team['team_name'],tri,pid,r['player_name'],r['games'],
             r['points'],r['field_goals'],r['field_goal_attempts'],r['free_throws'],r['free_throw_attempts'],
             r['source_id'],'historical_identity_v1',stamp,'partial'))
    for (season,tid),info in expected.items():
        imported = {r[0] for r in db.execute("SELECT player_id FROM team_season_appearances WHERE season=? AND team_id=? AND season_type='Regular Season'", (season,tid))}
        db.execute('INSERT OR REPLACE INTO archive_roster_coverage VALUES(?,?,?,?,?,?,?)',
            (season,tid,len(info['players']),len(info['players'] & imported),info['file'],info['hash'],stamp))
    db.commit()
    result = {'internal_identities':db.execute('SELECT count(*) FROM archive_player_identity').fetchone()[0],
              'rosters_checked':len(expected), 'players':db.execute('SELECT count(*) FROM players').fetchone()[0]}
    db.close()
    return result


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',type=Path,required=True)
    print(json.dumps(materialize(parser.parse_args().database)))
