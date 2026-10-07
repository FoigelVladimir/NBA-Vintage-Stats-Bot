"""Import year-by-year official awards from a saved web extraction; never uses network."""
import argparse
import hashlib
import json
import re
import sqlite3
import unicodedata
from datetime import datetime, timezone
from pathlib import Path


def normalize(name):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode().lower())


def parse(text):
    blocks = text.split('NBA All-Star Game MVPs | NBA.com')
    finals = re.findall(r'^L\d+: (\d{4}-\d{2}): ([^,\n]+), ([^\n]+)',blocks[0],re.M)
    stars = re.findall(r'^L\d+: (\d{4}) — ([^,\n]+), ([^\n]+)',blocks[1],re.M) if len(blocks)>1 else []
    return [('finals_mvp',season,name,team) for season,name,team in finals] + [
        ('all_star_mvp',f'{int(year)-1}-{int(year)%100:02d}',name,team) for year,name,team in stars]


def import_awards(database, artifact, season_awards_artifact=None):
    raw = artifact.read_bytes()
    observations = parse(raw.decode('utf-8'))
    if len(observations)<100:
        raise ValueError('Official award lists incomplete; refuse partial/unrecognized extraction')
    digest = hashlib.sha256(raw).hexdigest()
    db = sqlite3.connect(database)
    db.execute('CREATE TABLE IF NOT EXISTS archive_event_awards (event TEXT NOT NULL,season TEXT NOT NULL,player_name TEXT NOT NULL,player_id INTEGER,team_label TEXT NOT NULL,source_url TEXT NOT NULL,source_file TEXT NOT NULL,source_sha256 TEXT NOT NULL,retrieved_at TEXT NOT NULL,transform_rule TEXT NOT NULL,PRIMARY KEY(event,season,player_name))')
    ids = {}
    for ident,name in db.execute('SELECT id,full_name FROM players'):
        ids.setdefault(normalize(name),set()).add(ident)
    counts = {'observations':len(observations),'imported':0,'unknown_ids':0}
    db.execute('CREATE TABLE IF NOT EXISTS archive_award_conflicts (event TEXT,season TEXT,existing_name TEXT,observed_name TEXT,source_sha256 TEXT,PRIMARY KEY(event,season,observed_name))')
    for event,season,names,teams in observations:
        source_url = 'https://www.nba.com/news/history-'+('finals-mvp-winners' if event=='finals_mvp' else 'all-star-game-mvp')
        for name in names.split('/'):
            matches = ids.get(normalize(name),set())
            ident = next(iter(matches)) if len(matches)==1 else None
            if event=='finals_mvp':
                previous=db.execute('SELECT finals_mvp FROM season_archives WHERE season_id=?',(season,)).fetchone()
            else:
                previous=db.execute('SELECT mvp_name FROM historical_all_star_games WHERE season=?',(season,)).fetchone()
            if previous and previous[0] and normalize(previous[0]) != normalize(names):
                db.execute('INSERT OR IGNORE INTO archive_award_conflicts VALUES(?,?,?,?,?)',(event,season,previous[0],names,digest))
                continue
            old = db.execute('SELECT player_id,team_label FROM archive_event_awards WHERE event=? AND season=? AND player_name=?',(event,season,name)).fetchone()
            if old is not None and old != (ident,teams):
                raise ValueError(f'Conflict: {event}/{season}/{name}')
            db.execute('INSERT OR IGNORE INTO archive_event_awards VALUES(?,?,?,?,?,?,?,?,?,?)',
                (event,season,name,ident,teams,source_url,str(artifact.name),digest,datetime.now(timezone.utc).isoformat(),
                 'explicit official year-by-year list; joint winners split; exact unique normalized catalogue name'))
            counts['imported']+=1
            counts['unknown_ids']+=ident is None
    if season_awards_artifact:
        other=season_awards_artifact.read_bytes()
        sha=hashlib.sha256(other).hexdigest()
        text=other.decode('utf-8')
        labels={'MVP':'mvp','Rookie of the Year':'roy','Defensive Player':'dpoy',
                'Most Improved':'mip','Sixth Man':'smoy','Clutch Player':'clutch_poy'}
        for label,event in labels.items():
            winners=set(re.findall('Kia '+re.escape(label)+r': ([^\n]+)',text))
            if len(winners)!=1:
                raise ValueError('Missing or conflicting explicit 2026 winner: '+label)
            name=winners.pop()
            matches=ids.get(normalize(name),set())
            ident=next(iter(matches)) if len(matches)==1 else None
            previous=db.execute('SELECT player_name FROM historical_season_awards WHERE season=? AND award=?',('2025-26',event)).fetchall()
            if event=='mvp':
                prior=db.execute('SELECT season_mvp FROM season_archives WHERE season_id=?',('2025-26',)).fetchone()
                previous += [(prior[0],)] if prior and prior[0] else []
            if any(normalize(r[0]) != normalize(name) for r in previous):
                db.execute('INSERT OR IGNORE INTO archive_award_conflicts VALUES(?,?,?,?,?)',(event,'2025-26','/'.join(r[0] for r in previous),name,sha))
                continue
            db.execute('INSERT OR IGNORE INTO archive_event_awards VALUES(?,?,?,?,?,?,?,?,?,?)',
                (event,'2025-26',name,ident,'','https://www.nba.com/awards/2026',season_awards_artifact.name,sha,
                 datetime.now(timezone.utc).isoformat(),'explicit official 2026 winner navigation; MVP also confirmed by linked official AP result; exact unique normalized name'))
            counts['imported']+=1
            counts['unknown_ids']+=ident is None
    db.commit()
    db.close()
    return counts


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--database',type=Path,required=True)
    p.add_argument('--artifact',type=Path,required=True)
    p.add_argument('--season-awards-artifact',type=Path)
    a=p.parse_args()
    print(json.dumps(import_awards(a.database,a.artifact,a.season_awards_artifact)))
