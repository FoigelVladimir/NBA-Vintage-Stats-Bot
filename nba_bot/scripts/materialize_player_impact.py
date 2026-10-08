"""Offline impact aggregates: unique played regular-season games and full usage inputs."""
import argparse
import hashlib
from pathlib import Path
from collections import defaultdict
from datetime import datetime, timezone
import json
import math
import re
import sqlite3


def number(value):
    try:
        result=float(value)
        return result if math.isfinite(result) else None
    except (TypeError,ValueError):
        return None


def build(database):
    db=sqlite3.connect(database)
    db.row_factory=sqlite3.Row
    db.executescript('''
      CREATE TABLE IF NOT EXISTS archive_impact_derivations(
        run_key TEXT PRIMARY KEY,script_sha256 TEXT,source_hashes_json TEXT,
        fetched_at TEXT,rule TEXT);
      CREATE TABLE IF NOT EXISTS archive_player_game_impact(
        game_id TEXT, player_id INTEGER, season TEXT, plus_minus REAL,
        evidence_json TEXT, status TEXT, PRIMARY KEY(game_id,player_id));
      CREATE TABLE IF NOT EXISTS archive_player_impact(
        player_id INTEGER, season TEXT, games INTEGER, expected_games INTEGER,
        plus_minus REAL, complete INTEGER, first_game TEXT, last_game TEXT,
        PRIMARY KEY(player_id,season));
      CREATE TABLE IF NOT EXISTS archive_player_career_usage(
        player_id INTEGER PRIMARY KEY, usage REAL, complete INTEGER,
        seasons INTEGER, expected_seasons INTEGER, evidence_json TEXT, rule TEXT);
    ''')
    # Replace only owned derived tables; candidate observations remain immutable.
    for table in ('archive_player_game_impact','archive_player_impact','archive_player_career_usage'):
        db.execute('DELETE FROM '+table)
    db.execute('''INSERT INTO archive_player_game_impact
      SELECT LTRIM(game_id,'0'),CAST(player_id AS INTEGER),
        printf('%04d-%02d',
          (CASE WHEN CAST(SUBSTR(LTRIM(game_id,'0'),2,2) AS INTEGER)>=46 THEN 1900 ELSE 2000 END)+CAST(SUBSTR(LTRIM(game_id,'0'),2,2) AS INTEGER),
          ((CASE WHEN CAST(SUBSTR(LTRIM(game_id,'0'),2,2) AS INTEGER)>=46 THEN 1900 ELSE 2000 END)+CAST(SUBSTR(LTRIM(game_id,'0'),2,2) AS INTEGER)+1)%100),
        CASE WHEN MIN(plus_minus)=MAX(plus_minus) THEN MIN(plus_minus) ELSE NULL END,
        JSON_GROUP_ARRAY(JSON_OBJECT('source',source_id,'row',source_row,'sha256',source_sha256)),
        CASE WHEN MIN(plus_minus)=MAX(plus_minus) THEN 'accepted' ELSE 'conflict' END
      FROM candidate_game_player_observation
      WHERE plus_minus IS NOT NULL AND LENGTH(LTRIM(game_id,'0'))=8
        AND SUBSTR(LTRIM(game_id,'0'),1,1)='2'
        AND (CAST(SUBSTR(LTRIM(game_id,'0'),2,2) AS INTEGER)>=96
             OR CAST(SUBSTR(LTRIM(game_id,'0'),2,2) AS INTEGER)<46)
        AND CAST(REPLACE(minutes_raw,':','.') AS REAL)>0
        AND player_id GLOB '[0-9]*'
        AND COALESCE(JSON_EXTRACT(raw_values_json,'$.comment'),'')=''
      GROUP BY LTRIM(game_id,'0'),CAST(player_id AS INTEGER)
    ''')
    expected={}
    groups=defaultdict(list)
    identities={r['bref_player_id']:int(r['nba_person_id']) for r in db.execute(
        "SELECT * FROM archive_player_id_crosswalk WHERE mapping_status='unique_name_candidate'")}
    for row in db.execute("SELECT * FROM candidate_player_season_stats WHERE league IN ('NBA','BAA')"):
        if row['bref_player_id'] in identities:
            groups[(identities[row['bref_player_id']],row['season_end_year'])].append(dict(row))
    team_totals={}
    for r in db.execute("SELECT * FROM bref_team_totals WHERE lg IN ('NBA','BAA') AND abbreviation NOT IN ('NA','')"):
        team_totals[(int(r['season']),r['abbreviation'])]=dict(r)
    usage=defaultdict(list)
    for (player,year),rows in groups.items():
        total=[r for r in rows if re.fullmatch(r'\d+TM|TOT',r['team_code'] or '')]
        stints=[r for r in rows if not re.fullmatch(r'\d+TM|TOT',r['team_code'] or '')]
        games=total[0]['games'] if len(total)==1 else sum(r['games'] for r in stints) if stints and all(r['games'] is not None for r in stints) else None
        season=f'{year-1}-{year%100:02d}'
        expected[(player,season)]=games
        used,opportunities=0.0,0.0
        evidence=[]
        good=bool(stints) and games is not None and sum(r['games'] or 0 for r in stints)==games
        for r in stints:
            team=team_totals.get((year,r['team_code']))
            inputs=[number(r[k]) for k in ('field_goal_attempts','free_throw_attempts','turnovers','minutes')]
            team_inputs=[number(team[k]) for k in ('fga','fta','tov','mp')] if team else []
            if None in inputs or len(team_inputs)!=4 or None in team_inputs or inputs[3]<=0 or team_inputs[3]<=0:
                good=False
                continue
            fga,fta,tov,minutes=inputs
            tfga,tfta,ttov,tminutes=team_inputs
            used+=fga+.44*fta+tov
            opportunities+=(minutes/(tminutes/5))*(tfga+.44*tfta+ttov)
            evidence.append(dict(season=season,team=r['team_code'],player_row=r['source_row'],
                player_sha=r['source_sha256'],team_row=team['source_row'],team_sha=team['source_sha256']))
        usage[player].append((good,used,opportunities,evidence))
    for r in db.execute('''SELECT player_id,season,COUNT(*) AS games,SUM(plus_minus) AS total,
        MIN(game_id) AS first_game,MAX(game_id) AS last_game
        FROM archive_player_game_impact WHERE status='accepted' GROUP BY player_id,season''').fetchall():
        games=r['games']; wanted=expected.get((r['player_id'],r['season']))
        db.execute('INSERT INTO archive_player_impact VALUES(?,?,?,?,?,?,?,?)',
            (r['player_id'],r['season'],games,wanted,r['total']/games,int(wanted==games),r['first_game'],r['last_game']))
    for player,seasons in usage.items():
        complete=all(r[0] for r in seasons)
        numerator=sum(r[1] for r in seasons)
        denominator=sum(r[2] for r in seasons)
        db.execute('INSERT INTO archive_player_career_usage VALUES(?,?,?,?,?,?,?)',
            (player,numerator/denominator if complete and denominator>0 else None,int(complete),
             sum(r[0] for r in seasons),len(seasons),json.dumps([e for r in seasons for e in r[3]]),
             'sum(FGA+.44*FTA+TOV) / sum(player MP/(team MP/5)*(team FGA+.44*FTA+TOV)); club stints only, reconciled total GP; all career seasons required'))
    script_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    source_hashes = sorted({row[0] for row in db.execute(
        'SELECT DISTINCT source_sha256 FROM candidate_game_player_observation')})
    run_key = hashlib.sha256((script_hash + json.dumps(source_hashes)).encode()).hexdigest()
    db.execute('INSERT OR IGNORE INTO archive_impact_derivations VALUES(?,?,?,?,?)',
        (run_key, script_hash, json.dumps(source_hashes), datetime.now(timezone.utc).isoformat(),
         'Unique normalized regular-season NBA game/person; positive played minutes, no DNP; '
         'explicit plus-minus from 1996-97 onward, agreeing observations only; denominator accepted games; '
         'career usage pooled from all reconciled club components, never seasonal-percent average'))
    db.commit()
    result={t:db.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in
            ('archive_player_game_impact','archive_player_impact','archive_player_career_usage')}
    result['conflicting_games']=db.execute("SELECT COUNT(*) FROM archive_player_game_impact WHERE status='conflict'").fetchone()[0]
    db.close()
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--database',required=True)
    print(json.dumps(build(p.parse_args().database)))
