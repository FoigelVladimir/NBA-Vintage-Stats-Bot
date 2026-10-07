"""Offline official finals results and conservatively evidenced champion participants."""
import argparse
from collections import defaultdict,Counter
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from connect_archive_sections import game_season_year, normalized


def import_finals(database,artifact,resolution_artifact=None):
    raw=artifact.read_bytes()
    sha=hashlib.sha256(raw).hexdigest()
    parsed=set(re.findall(r'^L\d+: (\d{4}-\d{2}) —\s*(.+?) def\. (.+?)\s*,\s*(\d-\d)\s*$',raw.decode('utf-8'),re.M))
    if len(parsed)!=80:
        raise ValueError(f'Incomplete or conflicting official finals list: {len(parsed)}')
    db=sqlite3.connect(database)
    db.row_factory=sqlite3.Row
    db.execute('CREATE TABLE IF NOT EXISTS archive_official_finals (season TEXT PRIMARY KEY,champion_name TEXT,runner_up_name TEXT,score TEXT,champion_team_id INTEGER,runner_up_team_id INTEGER,status TEXT,source_url TEXT,source_file TEXT,source_sha256 TEXT,retrieved_at TEXT,transform_rule TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS archive_champion_evidence (season TEXT,player_id INTEGER,games_json TEXT,game_source_sha256 TEXT,official_source_sha256 TEXT,transform_rule TEXT,PRIMARY KEY(season,player_id))')
    db.execute('CREATE TABLE IF NOT EXISTS archive_official_finals_resolution (season TEXT PRIMARY KEY,score TEXT,source_url TEXT,source_file TEXT,source_sha256 TEXT,transform_rule TEXT)')
    if resolution_artifact:
        resolution=resolution_artifact.read_bytes()
        text=resolution.decode('utf-8')
        if 'Season Review: 1951-52' not in text or 'Minneapolis defeated New York (4-3)' not in text or 'NBA Finals' not in text:
            raise ValueError('Unrecognized explicit finals resolution artifact')
        previous=db.execute("SELECT finals_score FROM season_archives WHERE season_id='1951-52'").fetchone()
        if not previous or previous[0]!='4-3':
            raise ValueError('Official recap resolution does not agree with selected game archive')
        db.execute('INSERT OR IGNORE INTO archive_official_finals_resolution VALUES(?,?,?,?,?,?)',
            ('1951-52','4-3','https://www.nba.com/news/history-season-review-1951-52',resolution_artifact.name,
             hashlib.sha256(resolution).hexdigest(),'NBA seasonal recap and selected complete game series agree; generic champions list erroneous score retained for audit'))
    identities=defaultdict(set)
    for r in db.execute('SELECT * FROM archive_team_season_identity'):
        identities[(r['season'],normalized(r['team_name']))].add(int(r['team_id']))
    conflicts=[]
    accepted={}
    for period,winner,loser,score in sorted(parsed):
        previous=db.execute('SELECT champion_name,runner_up_name,finals_score FROM season_archives WHERE season_id=?',(period,)).fetchone()
        disputed=previous and any(v and normalized(v)!=normalized(new) for v,new in zip(previous,(winner,loser,score)))
        if disputed:
            conflicts.append(period)
        ids=[identities[(period,normalized(name))] for name in (winner,loser)]
        winner_id,loser_id=[next(iter(matches)) if len(matches)==1 else None for matches in ids]
        row=(period,winner,loser,score,winner_id,loser_id,'conflict' if disputed else 'accepted',
             'https://www.nba.com/news/history-nba-champions',artifact.name,sha,datetime.now(timezone.utc).isoformat(),
             'explicit official winner, finalist and score; exact unique dated team name; compare existing archived final')
        old=db.execute('SELECT champion_name,runner_up_name,score,source_sha256 FROM archive_official_finals WHERE season=?',(period,)).fetchone()
        if old and tuple(old)!=(winner,loser,score,sha):
            raise ValueError('Changed official finals artifact requires explicit version review')
        db.execute('INSERT OR IGNORE INTO archive_official_finals VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',row)
        resolution=db.execute('SELECT score FROM archive_official_finals_resolution WHERE season=?',(period,)).fetchone()
        if resolution and previous and normalized(previous[0])==normalized(winner) and normalized(previous[1])==normalized(loser) and previous[2]==resolution[0]:
            accepted_score=resolution[0]
            conflicts.remove(period)
        else:
            accepted_score=score if not disputed else None
        if accepted_score and winner_id and loser_id:
            accepted[int(period[:4])+1]=(period,winner,accepted_score,winner_id,loser_id)
    games=defaultdict(dict)
    for r in db.execute("SELECT * FROM candidate_game_observation WHERE source_id='eoin_v515' AND source_competition_label='Playoffs'"):
        year=game_season_year(r)
        final=accepted.get(year)
        if final and {int(r['home_team_id'] or 0),int(r['away_team_id'] or 0)}=={final[3],final[4]}:
            games[year][str(int(r['game_id']))]=dict(r)
    validated={}
    for year,rows in games.items():
        final=accepted[year]
        victories=Counter()
        for game in rows.values():
            if game['home_score'] is None or game['away_score'] is None or game['home_score']==game['away_score']:
                break
            victories[int(game['home_team_id'] if game['home_score']>game['away_score'] else game['away_team_id'])]+=1
        else:
            actual=f'{victories[final[3]]}-{victories[final[4]]}'
            if actual==final[2] and len(rows)==sum(victories.values()):
                validated[year]=final
    members=defaultdict(list)
    missing=set()
    catalogue={r[0] for r in db.execute('SELECT id FROM players')}
    for r in db.execute("SELECT * FROM candidate_game_player_observation WHERE source_id='eoin_v515' AND source_competition_label='Playoffs'"):
        game_key=str(int(r['game_id']))
        # Source player years can differ by one; the validated game determines the season.
        candidates=[y for y in (r['season_end_year']-1,r['season_end_year'],r['season_end_year']+1) if y in validated and game_key in games[y]]
        if len(candidates)!=1:
            continue
        year=candidates[0]
        final=validated[year]
        if int(r['team_id'] or 0)!=final[3]:
            continue
        minutes=str(r['minutes_raw'] or '')
        try:
            duration=float(minutes.split(':')[0])+float(minutes.split(':')[1])/60 if ':' in minutes else float(minutes)
        except ValueError:
            continue
        if duration<=0 or json.loads(r['raw_values_json']).get('comment'):
            continue
        pid=int(r['player_id'])
        if pid not in catalogue:
            missing.add(pid)
            continue
        members[(year,pid)].append(dict(r))
    for (year,pid),observations in members.items():
        period,name,score,team_id,other=validated[year]
        names={r['player_name'] for r in observations}
        if len(names)!=1:
            continue
        player_name=names.pop()
        old=db.execute('SELECT team_id,player_name FROM historical_champion_rosters WHERE season=? AND player_id=?',(period,pid)).fetchone()
        if old and tuple(old)!=(team_id,player_name):
            raise ValueError('Conflicting champion participant')
        db.execute('INSERT OR IGNORE INTO historical_champion_rosters(season,champion_year,team_id,team_name,player_id,player_name) VALUES(?,?,?,?,?,?)',
                   (period,str(year),team_id,name,pid,player_name))
        hashes=sorted({r['source_sha256'] for r in observations})
        db.execute('INSERT OR IGNORE INTO archive_champion_evidence VALUES(?,?,?,?,?,?)',
                   (period,pid,json.dumps(sorted({r['game_id'] for r in observations})),json.dumps(hashes),sha,
                    'positive playing time for official champion in a complete final series matching official score; confirmed participants only, not complete roster or ring recipients'))
    db.commit()
    result=dict(finals=len(parsed),conflict_seasons=conflicts,complete_game_series=len(validated),
                confirmed_champion_participants=len(members),missing_catalogue_ids=sorted(missing))
    db.close()
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--database',type=Path,required=True)
    p.add_argument('--artifact',type=Path,required=True)
    p.add_argument('--resolution-artifact',type=Path)
    a=p.parse_args()
    print(json.dumps(import_finals(a.database,a.artifact,a.resolution_artifact)))
