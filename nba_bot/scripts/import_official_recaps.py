"""Import cached NBA season-review lists offline, preserving raw publications.

This importer has no HTTP client. Its inputs are saved, dated primary-source
extractions. A result conflicting with the selected archive is unresolved.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from import_official_guide import import_series, norm


def parse(text, source_hash):
    blocks=re.split(r'(?m)(?=^Season Review:)', text)
    for block in blocks:
        url=re.search(r'https://www\.nba\.com/news/(?:history-)?season-review-(\d{4}-\d{2})',block[:500])
        if not url:
            continue
        season=url[1]
        stage=None
        for line in block.splitlines():
            line=re.sub(r'^L\d+:\s*', '',line).strip()
            lower=line.lower()
            if lower=='nba finals':
                stage='NBA FINALS'
            elif re.fullmatch(r'(?:eastern|western|central)?\s*(?:conference|division)?\s*(?:first round|semifinals|finals|quarterfinals)',lower):
                if 'semifinals' in lower:
                    stage='SEMIFINALS'
                elif 'quarterfinals' in lower or 'first round' in lower:
                    stage='FIRST ROUND'
                elif 'finals' in lower:
                    stage='CONFERENCE FINALS'
            match=re.fullmatch(r'(.+?) defeated (.+?)\s*\((\d+)[\-–](\d+)\)', line)
            if match and stage:
                winner,loser,wins,losses=match.groups()
                yield dict(kind='series',season=season,round_header=stage,team1=winner,team2=loser,
                    winner=winner,score=f'{wins}-{losses}',raw=line,page=None,
                    source_url=url[0],source_sha256=source_hash)
            leader=re.fullmatch(r'Points\s*[—–-]\s*(.+?),\s*(.+?)\s*\((\d+\.\d+)\)', line)
            if not leader:
                leader=re.fullmatch(r'Points\s*[—–-]\s*(.+?),\s*(\d+\.\d+)\s*(?:pts|ppg)',line)
                if leader:
                    yield dict(kind='scoring',season=season,name=leader[1],ppg=float(leader[2]),raw=line,
                        source_url=url[0],source_sha256=source_hash)
            else:
                yield dict(kind='scoring',season=season,name=leader[1],ppg=float(leader[3]),raw=line,
                    source_url=url[0],source_sha256=source_hash)


def run(database, paths):
    db=sqlite3.connect(database);db.row_factory=sqlite3.Row
    db.execute('''CREATE TABLE IF NOT EXISTS archive_scoring_leaders(
        season TEXT PRIMARY KEY, player_id INTEGER, player_name TEXT,
        ppg REAL, source_url TEXT, source_sha256 TEXT, source_row TEXT,
        fetched_at TEXT, rule TEXT)''')
    counts=Counter();stamp=datetime.now(timezone.utc).isoformat()
    players={}
    for r in db.execute('SELECT id,full_name FROM players'):
        players.setdefault(norm(r['full_name']),[]).append(dict(r))
    all_series=[]
    for path in paths:
        path=Path(path);digest=hashlib.sha256(path.read_bytes()).hexdigest()
        for row in parse(path.read_text(encoding='utf-8'),digest):
            if row['kind']=='series':
                all_series.append(row)
                continue
            season=row['season'];old=db.execute('SELECT * FROM archive_scoring_leaders WHERE season=?',(season,)).fetchone()
            if old and (norm(old['player_name'])!=norm(row['name']) or old['ppg']!=row['ppg']):
                db.execute('INSERT OR IGNORE INTO guide_import_issues VALUES(?,?,?,?,?)',
                    ('scoring',season,row['name'],'Conflicting scoring leader; no maximum-PPG substitution',row['raw']))
                counts['scoring_conflicts']+=1
                continue
            found=players.get(norm(row['name']),[])
            person=found[0] if len(found)==1 else None
            db.execute('INSERT OR IGNORE INTO archive_scoring_leaders VALUES(?,?,?,?,?,?,?,?,?)',
                (season,person['id'] if person else None,person['full_name'] if person else row['name'],row['ppg'],
                 row['source_url'],digest,row['raw'],stamp,'Explicit NBA season-review Points leader and PPG; never unqualified maximum of player rows'))
            counts['scoring']+=1
    counts.update(import_series(db,all_series,'',stamp))
    db.commit();db.close()
    return dict(counts)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--database',required=True);p.add_argument('sources',nargs='+')
    a=p.parse_args();print(json.dumps(run(a.database,a.sources)))
