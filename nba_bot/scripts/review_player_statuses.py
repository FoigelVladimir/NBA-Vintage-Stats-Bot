"""Review a fixed unknown catalogue against immutable, locally verified archives.

This deliberately leaves unresolved identities and contemporary contracts open.
An old Active flag, roster absence and an empty career are never status evidence.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import unicodedata


def normalized(value):
    value = unicodedata.normalize('NFKD', (value or '').casefold().replace('ı', 'i').replace('ł', 'l'))
    return re.sub(r'[^a-z0-9]', '', ''.join(c for c in value.lower() if not unicodedata.combining(c)))


def school(value):
    # No guessed abbreviation equivalences (e.g. USC or UCLA).
    return normalized(re.sub(r'\b(university|college|of|the)\b', '', value or '', flags=re.I))


def compatible_names(left, right):
    if normalized(left) == normalized(right):
        return True
    a, b = (re.findall(r'[a-z]+', unicodedata.normalize('NFKD', v.lower())) for v in (left, right))
    for tokens in (a, b):
        while len(tokens) > 1 and tokens[-1] in ('jr', 'sr', 'ii', 'iii', 'iv'):
            tokens.pop()
    # A surname proposes an alias candidate; it NEVER confirms identity by itself.
    return bool(a and b and a[-1] == b[-1])


def match_traits(profile, drafts, career, bref_drafts):
    traits, conflicts = [], []
    dob = (profile or {}).get('birthdate')
    if dob and career.get('birth_date'):
        if dob[:10] == career['birth_date'][:10]:
            traits.append('birth_date')
        else:
            conflicts.append('birth_date')
    schools = [d.get('organization') for d in drafts]
    if profile:
        schools.append(profile.get('school'))
    # The draft source has a single affiliation; career lists can contain transfers.
    career_schools = {school(career.get('college'))}
    career_schools.update(school(d.get('college_or_affiliation')) for d in bref_drafts)
    career_schools.discard('')
    if career_schools and any(school(v) in career_schools for v in schools if v):
        traits.append('college')
    years = {str(d['season']) for d in drafts}
    if profile and str(profile.get('draft_year', '')).isdigit():
        years.add(str(profile['draft_year']))
    career_years = {str(d['season_end_year']) for d in bref_drafts}
    if years and career_years:
        if years & career_years:
            traits.append('draft_year')
        else:
            conflicts.append('draft_year')
    # Twins can share DOB, college and draft year. Explicit picks disambiguate
    # them, but year and pick are not counted as two independent traits.
    picks = {(str(d['season']), int(d['overall_pick'])) for d in drafts if d.get('overall_pick') and int(d['overall_pick']) > 0}
    if profile and str(profile.get('draft_year', '')).isdigit() and str(profile.get('draft_number', '')).isdigit() and int(profile['draft_number']) > 0:
        picks.add((str(profile['draft_year']), int(profile['draft_number'])))
    bref_picks = {(str(d['season_end_year']), int(d['overall_pick'])) for d in bref_drafts if d.get('overall_pick') and int(d['overall_pick']) > 0}
    comparable_years = {p[0] for p in picks} & {p[0] for p in bref_picks}
    if comparable_years and not any(p in bref_picks for p in picks if p[0] in comparable_years):
        conflicts.append('draft_pick')
    return traits, conflicts


def qualified_matches(name, profile, drafts, careers, draft_index):
    matches, rejected = [], []
    for career in careers:
        if not compatible_names(name, career['full_name']):
            continue
        traits, conflicts = match_traits(profile, drafts, career, draft_index.get(career['bref_player_id'], []))
        item = {'bref_player_id': career['bref_player_id'], 'name': career['full_name'],
                'traits': traits, 'conflicts': conflicts}
        if len(traits) >= 2 and not conflicts:
            matches.append((career, item))
        else:
            rejected.append(item)
    return matches, rejected


def decide(profile, match, participation, currently_active, archive_year=2026, nba_games=None, nba_identity=None):
    if currently_active:
        return 'active', 'Accepted current NBA roster with the same official NBA ID'
    if (participation and participation['last_year'] >= archive_year) or (nba_games and nba_games['last_year'] >= archive_year):
        return 'unknown', 'Recent NBA/BAA appearances supersede the old profile; a contemporary contract or explicit career event is still required'
    latest=max((r['last_year'] for r in (participation,nba_games) if r),default=0)
    if (profile and profile['rosterstatus']=='Active') or (nba_identity and nba_identity['is_active']==1) or latest>2023:
        return 'unknown', 'Last archived appearance is not proof of a closed NBA career; cached Active or subsequent games contradict the old status'
    if match and participation and participation['last_year'] < archive_year:
        return 'historical', 'Qualified biography match and documented NBA/BAA appearances with a closed archived interval'
    if profile and profile['rosterstatus'] == 'Inactive' and profile['nba_flag'] == 'Y' and profile['games_played_flag'] == 'Y' and int(profile['to_year']) < 2023:
        return 'historical', 'Shared official NBA ID; archived NBA participation and explicitly inactive, closed career interval'
    if nba_identity and nba_identity['is_active'] == 0 and nba_games and nba_games['last_year'] <= 2023:
        return 'historical', 'Shared official NBA ID in accepted boxscores and explicitly inactive NBA archive catalogue; historical NBA career only'
    if match and participation:
        return 'unknown', 'NBA/BAA participation exists, but a contemporary contract or explicit career event is still required'
    if profile and profile['rosterstatus'] == 'Active':
        return 'unknown', 'Archived Active flag is not a current-season contract; current status evidence is required'
    if profile:
        return 'unknown', 'NBA profile flags do not independently prove a closed NBA career or zero NBA/BAA appearances'
    return 'unknown', 'No unique identity supported by two independent biography traits or a shared authoritative identifier'


def snapshot(db, item, stamp):
    raw = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    digest = hashlib.sha256(raw.encode()).hexdigest()
    key = f"player_status_review::{item['player_id']}"
    prior = db.execute('SELECT id FROM data_snapshots WHERE data_key=? AND content_sha256=?', (key, digest)).fetchone()
    if prior:
        return prior[0], digest
    accepted = item['status'] != 'unknown'
    cursor = db.execute('''INSERT INTO data_snapshots
        (data_key,kind,payload,source,source_version,source_family,content_sha256,
         fetched_at,fresh_until,coverage_status,verification_status,known_fields,accepted,rejection_reason)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
        (key, 'player_status_review', raw, item['source_url'] or 'local:status-review',
         'status-review-v2', 'archive_status', digest, stamp, stamp,
         'complete' if accepted else 'partial', 'identity_verified' if accepted else 'unresolved',
         json.dumps(['player_id', 'status', 'evidence']), int(accepted), None if accepted else item['reason']))
    return cursor.lastrowid, digest


def review(database, nba_archive, baseline, output, attempts=None, apply=False):
    expected = json.loads(Path(baseline).read_text(encoding='utf-8'))['records']
    stamp = datetime.now(timezone.utc).isoformat()
    db = sqlite3.connect(database)
    db.row_factory = sqlite3.Row
    try:
        asset = db.execute("SELECT * FROM source_assets WHERE source_id='nbadb_v238' AND asset_kind='sqlite_reference'").fetchone()
        with Path(nba_archive).open('rb') as source:
            digest = hashlib.file_digest(source, 'sha256').hexdigest()
        if not asset or digest != asset['sha256']:
            raise ValueError('NBA archive hash differs from the accepted source manifest')
        nba = sqlite3.connect(Path(nba_archive).resolve().as_uri() + '?mode=ro', uri=True)
        nba.row_factory = sqlite3.Row
        try:
            profiles = {int(r['person_id']): dict(r) for r in nba.execute('SELECT * FROM common_player_info')}
            nba_identities = {int(r['id']): dict(r) for r in nba.execute('SELECT * FROM player')}
            nba_drafts = defaultdict(list)
            for row in nba.execute('SELECT * FROM draft_history'):
                if str(row['person_id']).isdigit():
                    nba_drafts[int(row['person_id'])].append(dict(row))
        finally:
            nba.close()
        careers = [dict(r) for r in db.execute('SELECT * FROM candidate_player')]
        draft_index = defaultdict(list)
        for row in db.execute("SELECT * FROM candidate_draft_pick WHERE league IN ('NBA','BAA')"):
            draft_index[row['bref_player_id']].append(dict(row))
        appearances = {r['bref_player_id']: dict(r) for r in db.execute("SELECT bref_player_id,min(season_end_year) first_year,max(season_end_year) last_year FROM candidate_player_season_stats WHERE league IN ('NBA','BAA') AND games>0 GROUP BY bref_player_id")}
        archive_year = max(r['last_year'] for r in appearances.values())
        nba_games = {r['person_id']:dict(r) for r in db.execute('''SELECT person_id,min(season) first_year,max(season) last_year,count(*) observed_appearances,
            min(source_row) sample_source_row,min(source_sha256) source_sha256
            FROM nba_stats_player_boxscores WHERE season_type_id IN ('2','4')
            AND (CAST(minutes AS REAL)>0 OR CAST(substr(minutes,instr(minutes,':')+1) AS REAL)>0)
            GROUP BY person_id''')}
        current = {r[0]: r[1] for r in db.execute('SELECT player_id,status FROM player_status_evidence')}
        identities = {r['internal_id']: dict(r) for r in db.execute('SELECT * FROM archive_player_identity')}
        retrieval = json.loads(Path(attempts).read_text(encoding='utf-8')) if attempts else []
        records = []
        for pid, original_name in expected:
            player = db.execute('SELECT * FROM players WHERE id=?', (pid,)).fetchone()
            if not player or player['full_name'] != original_name:
                raise ValueError(f'Baseline identity changed for {pid}; resolve before importing')
            profile, drafts = profiles.get(pid), nba_drafts.get(pid, [])
            matches, rejected = qualified_matches(original_name, profile, drafts, careers, draft_index)
            identity = identities.get(pid)
            # Internal source keys identify their own archive record, not a new NBA ID.
            if pid < 0 and identity and identity.get('bref_player_id'):
                matches = [(c, {'bref_player_id': c['bref_player_id'], 'name': c['full_name'],
                                'traits': ['shared_bref_identifier'], 'conflicts': []})
                           for c in careers if c['bref_player_id'] == identity['bref_player_id']]
            unique = matches[0] if len(matches) == 1 else None
            stats = appearances.get(unique[0]['bref_player_id']) if unique else None
            games, nba_identity = nba_games.get(pid), nba_identities.get(pid)
            status, reason = decide(profile, unique, stats, current.get(pid) == 'active', archive_year, games, nba_identity)
            link_conflicts = []
            if pid > 0 and unique:
                for link in db.execute('SELECT bref_player_id,nba_person_id FROM archive_player_id_crosswalk WHERE bref_player_id=? OR nba_person_id=?', (unique[0]['bref_player_id'], pid)):
                    if link['bref_player_id'] != unique[0]['bref_player_id'] or link['nba_person_id'] not in (None, pid):
                        link_conflicts.append(dict(link))
                if link_conflicts and not (profile and profile['nba_flag'] == 'Y' and profile['games_played_flag'] == 'Y' and profile['rosterstatus'] == 'Inactive'):
                    status, reason = 'unknown', 'Qualified biography conflicts with an existing source identity link; resolve the conflicting IDs first'
            if len(matches) > 1:
                status, reason = 'unknown', 'Multiple biography-qualified identities; individual disambiguation required'
            if pid < 0 and not stats:
                status, reason = 'unknown', 'Draft identity is recorded; explicit zero NBA/BAA appearances or a current NBA identity link is missing'
            url = f'https://www.basketball-reference.com/players/{unique[0]["bref_player_id"][0]}/{unique[0]["bref_player_id"]}.html' if unique else 'https://stats.nba.com/stats/commonplayerinfo' if profile else 'https://stats.nba.com/stats/playergamelog' if games else ''
            # Archive year is a coverage boundary, not today's verification date.
            effective = f'{stats["last_year"]}-06-30' if stats else f'{int(profile["to_year"])+1}-06-30' if profile else f'{games["last_year"]}-06-30' if games else ''
            item = {'policy_version':'status-review-v2','player_id': pid, 'player_name': original_name, 'status': status, 'reason': reason,
                    'source_url': url, 'effective_at': effective,
                    'checked_sources': [
                        {'url': 'https://github.com/wyattowalsh/basketball', 'scope': 'NBA DB v238: CommonPlayerInfo/DraftHistory/player', 'sha256': digest},
                        {'url': 'https://www.kaggle.com/datasets/sumitrodatta/nba-aba-baa-stats', 'scope': 'Accepted Basketball-Reference v56 career/draft/NBA-BAA appearances'},
                        {'url': 'https://stats.nba.com/stats/commonteamroster', 'scope': 'Accepted 30-team current roster packet; absence is not retirement'},
                    ],
                    'needed_evidence': None if status != 'unknown' else reason,
                    'evidence': {'nba_profile': profile, 'nba_drafts': drafts,
                                 'nba_catalogue_identity': nba_identity, 'nba_boxscore_participation': games,
                                 'nba_archive_sha256': digest,
                                 'nba_archive_origin': 'https://github.com/wyattowalsh/basketball',
                                 'qualified_match': unique[1] if unique else None,
                                 'bref_career': unique[0] if unique else None,
                                 'participation': stats, 'identity': {k:v for k,v in identity.items() if k != 'official_nba_id'} if identity else None,
                                 'existing_link_conflicts': link_conflicts,
                                 'ambiguous_matches': [m[1] for m in matches] if len(matches) > 1 else [],
                                 'rejected_candidates': rejected, 'retrieval_attempts': retrieval}}
            if apply:
                if pid > 0 and unique and not link_conflicts:
                    career = unique[0]
                    db.execute('''INSERT INTO archive_player_id_crosswalk
                        (bref_player_id,nba_person_id,full_name,normalized_name,mapping_status,mapping_method,bref_source_file,bref_source_sha256,eoin_source_file,eoin_source_sha256)
                        VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(bref_player_id) DO UPDATE SET
                        nba_person_id=excluded.nba_person_id,mapping_status=excluded.mapping_status,
                        mapping_method=excluded.mapping_method''',
                        (career['bref_player_id'],pid,original_name,normalized(original_name),
                         'verified_biography_match',json.dumps(unique[1],sort_keys=True),career['source_file'],
                         career['source_sha256'],'NBA DB v238: CommonPlayerInfo/DraftHistory',digest))
                    db.execute('UPDATE archive_player_identity SET official_nba_id=? WHERE bref_player_id=? AND (official_nba_id IS NULL OR official_nba_id=?)', (pid,career['bref_player_id'],pid))
                sid, sha = snapshot(db, item, stamp)
                item['snapshot_id'], item['snapshot_sha256'] = sid, sha
                # Never replace more recent/current/retirement evidence in this historical review.
                if status != 'unknown' and (current.get(pid) == 'unknown' or status=='historical' and current.get(pid)=='historical'):
                    prior=db.execute('SELECT source_sha256,fetched_at FROM player_status_evidence WHERE player_id=?',(pid,)).fetchone()
                    fetched=prior['fetched_at'] if prior and prior['source_sha256']==sha else db.execute('SELECT fetched_at FROM data_snapshots WHERE id=?',(sid,)).fetchone()[0]
                    db.execute('UPDATE player_status_evidence SET status=?,effective_at=?,source_url=?,source_sha256=?,fetched_at=? WHERE player_id=? AND status IN (?,?)',
                               (status, effective, url, sha, fetched, pid, 'unknown', status))
                    db.execute('UPDATE players SET is_active=? WHERE id=?', (1 if status in ('active', 'free_agent') else 0, pid))
                db.execute('INSERT INTO player_status_classification_audit VALUES(?,?,?) ON CONFLICT(player_id) DO UPDATE SET evidence=excluded.evidence,checked_at=excluded.checked_at',
                           (pid, json.dumps(item, ensure_ascii=False), stamp))
            records.append(item)
        if apply:
            db.commit()
        report = {'baseline_count': len(expected), 'reviewed': len(records), 'checked_at': stamp,
                  'counts': dict(Counter(r['status'] for r in records)), 'records': records}
        Path(output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        return {k: v for k, v in report.items() if k != 'records'}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('database', 'nba-archive', 'baseline', 'output'):
        parser.add_argument('--' + argument, type=Path, required=True)
    parser.add_argument('--attempts', type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    print(json.dumps(review(args.database, args.nba_archive, args.baseline, args.output, args.attempts, args.apply)))
