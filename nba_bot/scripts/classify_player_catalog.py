"""Classify the complete catalogue from accepted, dated source evidence only."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3


def classify(database, output):
    db=sqlite3.connect(database);db.row_factory=sqlite3.Row
    stamp=datetime.now(timezone.utc).isoformat()
    now=datetime.now(timezone.utc)
    year=now.year if now.month>=7 else now.year-1
    season=f'{year}-{(year+1)%100:02d}'
    rosters={}
    for row in db.execute("SELECT * FROM data_snapshots WHERE accepted=1 AND kind='get_team_roster' AND source_family='nba' AND coverage_status='complete' ORDER BY fetched_at,id"):
        value=json.loads(row['payload']).get('value',{})
        if value.get('season')==season and value.get('team_id') in range(1610612737,1610612767):
            # A blocked source must not become classification evidence.
            blocked=db.execute('SELECT 1 FROM source_issues WHERE blocks_publication=1 AND source=? AND (data_key IS NULL OR data_key=?)',(row['source'],row['data_key'])).fetchone()
            if not blocked:rosters[value['team_id']]=(row,value)
    active={}
    names=set()
    for row,value in rosters.values():
        for player in value.get('players',[]):
            if player['player_id']<=0:raise ValueError('non-NBA roster identity')
            active[player['player_id']]=(row,dict(player,team_id=value['team_id']))
            names.add(player['full_name'])
    # Canonical identities and explicit NBA/BAA participation across the archive.
    stats={r['bref_player_id']:r for r in db.execute("SELECT bref_player_id,min(season_end_year) first_year,max(season_end_year) last_year FROM candidate_player_season_stats WHERE league IN ('NBA','BAA') AND games>0 GROUP BY bref_player_id")}
    periods={r[0] for r in db.execute("SELECT DISTINCT season_end_year FROM candidate_player_season_stats WHERE league IN ('NBA','BAA')")}
    complete_archive=periods==set(range(1947,max(periods)+1))
    archive_year=max(periods)
    source_hash=db.execute('SELECT source_sha256 FROM candidate_player_season_stats LIMIT 1').fetchone()[0]
    crosswalk={r['nba_person_id']:r['bref_player_id'] for r in db.execute("SELECT * FROM archive_player_id_crosswalk WHERE mapping_status IN ('unique_name_candidate','verified_biography_match')")}
    identities={r['internal_id']:r for r in db.execute('SELECT * FROM archive_player_identity')}
    existing={r['player_id']:r for r in db.execute('SELECT * FROM player_status_evidence')}
    official_events={}
    for row in db.execute("SELECT * FROM data_snapshots WHERE kind='player_status_event' AND accepted=1 ORDER BY id"):
        document=json.loads(row['payload'])
        if hashlib.sha256(document['raw_document_utf8'].encode()).hexdigest()!=row['content_sha256']:
            raise ValueError('Official status event snapshot hash mismatch')
        event=document['event']
        if event not in json.loads(document['raw_document_utf8'])['events']:
            raise ValueError('Status event differs from its immutable source document')
        official_events[(event['player_id'],row['content_sha256'])]=(row,event)
    verified={};reviews={}
    for row in db.execute("SELECT * FROM data_snapshots WHERE kind='player_status_review' ORDER BY id"):
        payload=json.loads(row['payload'])
        canonical=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':'))
        if hashlib.sha256(canonical.encode()).hexdigest()!=row['content_sha256']:
            raise ValueError('Status evidence snapshot hash mismatch')
        reviews[payload['player_id']]=(row,payload)
        if row['accepted'] and row['verification_status']=='identity_verified':
            verified[(payload['player_id'],row['content_sha256'])]=row
    # New official NBA identities come from their actual roster ID, never guessed links.
    for pid,(row,p) in active.items():
        first,_,last=p['full_name'].partition(' ')
        db.execute('INSERT OR IGNORE INTO players(id,full_name,first_name,last_name,is_active,position) VALUES(?,?,?,?,1,?)',(pid,p['full_name'],first,last,p.get('position')))
    classifications=[]
    for player in db.execute('SELECT * FROM players').fetchall():
        pid=player['id'];identity=identities.get(pid);bref=identity['bref_player_id'] if identity else crosswalk.get(pid)
        status='unknown';url='';digest=hashlib.sha256(b'No sufficient source evidence').hexdigest();effective=stamp[:10];rule='No authoritative current status; roster absence is not retirement'
        prior=existing.get(pid)
        if prior and prior['status']=='retired':
            status='retired';url=prior['source_url'];digest=prior['source_sha256'];effective=prior['effective_at'];rule='Explicit retirement remains authoritative until explicit comeback'
        elif prior and prior['status'] in ('active','free_agent') and (pid,prior['source_sha256']) in official_events:
            row,event=official_events[(pid,prior['source_sha256'])]
            status=prior['status'];url=prior['source_url'];digest=prior['source_sha256'];effective=prior['effective_at'];rule=f"Preserved explicit official NBA career event snapshot {row['id']}"
        elif pid in active:
            row,_=active[pid];status='active';url='https://stats.nba.com/stats/commonteamroster';digest=row['content_sha256'];effective=row['fetched_at'][:10];rule=f"Accepted official {season} roster snapshot {row['id']}"
        elif prior and (pid,prior['source_sha256']) in verified and prior['status'] in ('historical','never_played_nba'):
            proof=verified[(pid,prior['source_sha256'])]
            if json.loads(proof['payload'])['status']!=prior['status']:
                raise ValueError('Status projection differs from accepted review evidence')
            status=prior['status'];url=prior['source_url'];digest=prior['source_sha256'];effective=prior['effective_at']
            rule=f"Preserved identity-verified status review snapshot {proof['id']}; an unknown recalculation cannot erase accepted evidence"
        elif bref in stats and stats[bref]['last_year']<archive_year and (player['is_active']==0 or pid<0 or (prior and prior['status']=='historical')):
            status='historical';url=f'https://www.basketball-reference.com/players/{bref[0]}/{bref}.html';digest=source_hash;effective=f'{archive_year}-06-30';rule='Confirmed NBA/BAA participation with closed archived career interval; not a professional-retirement announcement'
        elif identity and bref and bref not in stats and complete_archive and player['full_name'] not in names:
            drafts=db.execute('SELECT min(season_end_year) FROM candidate_draft_pick WHERE bref_player_id=?',(bref,)).fetchone()[0]
            if drafts and drafts<=archive_year:
                status='never_played_nba';url=f'https://www.basketball-reference.com/players/{bref[0]}/{bref}.html';digest=identity['source_sha256'];effective=f'{archive_year}-06-30';rule=f'Canonical draft identity; no NBA/BAA participation in complete 1946-47..{archive_year-1}-{archive_year%100:02d} archive; does not assert professional retirement'
        elif prior and prior['status']=='free_agent':
            status='free_agent';url=prior['source_url'];digest=prior['source_sha256'];effective=prior['effective_at'];rule='Previously confirmed free-agent event'
        active_flag=1 if status in ('active','free_agent') else 0 if status in ('retired','historical','never_played_nba') else None
        db.execute('UPDATE players SET is_active=? WHERE id=?',(active_flag,pid))
        if status=='active' and pid in active:
            db.execute('UPDATE players SET team_id=? WHERE id=?',(active[pid][1]['team_id'],pid))
        fetched=prior['fetched_at'] if prior and digest==prior['source_sha256'] else stamp
        db.execute('INSERT INTO player_status_evidence VALUES(?,?,?,?,?,?) ON CONFLICT(player_id) DO UPDATE SET status=excluded.status,effective_at=excluded.effective_at,source_url=excluded.source_url,source_sha256=excluded.source_sha256,fetched_at=excluded.fetched_at',(pid,status,effective,url,digest,fetched))
        item={'player_id':pid,'status':status,'source':url,'source_sha256':digest,'effective_at':effective,'transformation':rule}
        if pid in reviews:
            row,review=reviews[pid]
            item.update(review_snapshot_id=row['id'],review_reason=review['reason'],
                        identity_match=review.get('evidence',{}).get('qualified_match'))
        classifications.append(item)
    db.execute('CREATE TABLE IF NOT EXISTS player_status_classification_audit(player_id INTEGER PRIMARY KEY,evidence TEXT NOT NULL,checked_at TEXT NOT NULL)')
    for item in classifications:
        db.execute('INSERT OR REPLACE INTO player_status_classification_audit VALUES(?,?,?)',(item['player_id'],json.dumps(item,ensure_ascii=False),stamp))
    db.commit()
    counts={r[0]:r[1] for r in db.execute('SELECT status,count(*) FROM player_status_evidence GROUP BY status')}
    result={'season':season,'roster_teams':len(rosters),'roster_players':len(active),'complete_roster_packet':len(rosters)==30,'complete_archive':complete_archive,'counts':counts,'catalogue':classifications}
    Path(output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    db.close()
    return {k:v for k,v in result.items() if k!='catalogue'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--database',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();print(json.dumps(classify(a.database,a.output)))
