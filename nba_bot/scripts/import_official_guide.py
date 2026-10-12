"""Repeatable, offline import of dated tables from the production NBA Guide.

Extraction artifacts are inputs, not alternative facts: the original PDF hash
and page/row are retained for every accepted value. Ambiguous mappings and
disagreements remain recorded; no current-team lookup is used for old seasons.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import unicodedata

SOURCE_URL = 'https://cdn.nba.com/manage/2026/10/2026-27-NBA-Guide.pdf'
EXPECTED_HASH = 'c6766bee2dd74f948a08088693c8b187ae45cfb2c2cef539830472f6bdc06ed7'


def norm(value):
    value = unicodedata.normalize('NFKD', str(value)).casefold()
    value = re.sub(r'^la\s+', 'los angeles ', value)
    value = re.sub(r'^ft\.?\s+', 'fort ', value)
    return re.sub(r'[^a-z0-9]', '', value)


def parse_standings(text, season):
    """Read W/L at the right edge of the head-to-head matrix, never its cells."""
    group = None
    result = []
    modern = int(season[:4]) >= 1970
    for line in text.splitlines():
        title = re.fullmatch(r'\s*(EASTERN|WESTERN|CENTRAL|ATLANTIC|MIDWEST|PACIFIC|SOUTHEAST|SOUTHWEST|NORTHWEST) DIVISION\s*', line)
        if title:
            division = title[1]
            group = ({'ATLANTIC': 'East', 'CENTRAL': 'East', 'SOUTHEAST': 'East',
                      'MIDWEST': 'West', 'PACIFIC': 'West', 'NORTHWEST': 'West',
                      'SOUTHWEST': 'West'}.get(division) if modern else
                     {'EASTERN': 'East', 'WESTERN': 'West', 'CENTRAL': 'Central'}.get(division))
            continue
        if re.search(r'TEAM STATISTICS|HOME AND ROAD|INDIVIDUAL', line):
            group = None
        match = re.search(r'\s(\d+)\s+(\d+)\s+(\.\d{3}|1\.000)\s+(--|-|\d+(?:\.\d+)?|\.\d+)\*?\s*((?:10|\d)-(?:10|\d))\s+(Won|Lost)\s+(\d+)\s*$', line)
        if group and match:
            label = re.split(r'\s+(?:\d|--)\s', line.strip(), maxsplit=1)[0].strip()
            if not label or label in ('Team/Opp',):
                continue
            result.append(dict(label=label, conference=group, division=division,
                wins=int(match[1]), losses=int(match[2]), win_pct=float(match[3]),
                games_back=match[4] if not modern else '-', l10=match[5],
                streak=('W' if match[6]=='Won' else 'L') + match[7], raw=line.strip()))
    return result


def parse_honors(text):
    season, number = None, None
    for line in text.splitlines():
        line = line.strip()
        if re.fullmatch(r'\d{4}-\d{2}', line):
            season, number = line, None
        elif line in ('FIRST', 'SECOND', 'THIRD'):
            number = {'FIRST':1,'SECOND':2,'THIRD':3}[line]
        elif season and number and ',' in line and not line.startswith('History:'):
            name, team = line.split(',', 1)
            yield season, number, name.strip(), re.sub(r'\s*\(tie\)', '', team).strip(), line


def parse_guide_series(tables):
    """Keep each column's round headings separate; read centered finals whole."""
    for page, table in tables.items():
        season_match = re.search(r'(\d{4}-\d{2}) Review: (?:Regular Season/)?Playoffs', table['text'])
        if not season_match:
            continue
        season = season_match[1]
        for text, centered in [(table['text'], True)] + [(part, False) for part in table['halves']]:
            stage, pair = None, None
            for line in text.splitlines():
                line = line.strip()
                if line.startswith('NBA FI') and line != 'NBA FINALS':
                    stage, pair = None, None
                    continue
                if line in ('FIRST ROUND', 'QUARTERFINALS', 'SEMIFINALS', 'FINALS', 'NBA FINALS',
                            'CONFERENCE SEMIFINALS', 'CONFERENCE FINALS', 'DIVISION SEMIFINALS', 'DIVISION FINALS'):
                    stage, pair = line, None
                    continue
                match = re.fullmatch(r'#?\d*\s*(.+?)\s+vs\.\s+#?\d*\s*(.+)', line)
                if match and ' vs.' not in match[2] and stage:
                    pair = match.groups()
                    continue
                score = re.fullmatch(r'\((.+?) won (\d+)[-–](\d+)\)', line)
                if pair and score and ((centered and stage == 'NBA FINALS') or (not centered and stage != 'NBA FINALS')):
                    yield dict(season=season, page=int(page), round_header=stage,
                               team1=pair[0], team2=pair[1], winner=score[1],
                               score=f'{score[2]}-{score[3]}', raw=f'{pair[0]} vs. {pair[1]} {line}')
                    pair = None


def parse_all_star_results(pages):
    """Read explicit results and the MVP column, including shared awards."""
    for page in (154, 155):
        lines = pages[page].splitlines()
        header = next(line for line in lines if 'Most Valuable Player' in line)
        mvp_column = header.index('Most Valuable Player')
        pending = None
        for line in lines:
            match = re.match(r'^\s*(\d{4})—\s*([A-Za-z ]+?) (\d+), ([A-Za-z ]+?) (\d+)\s+((?:\([^)]*\)\s*)+)', line)
            if match:
                if pending:
                    yield pending
                year, first, a, second, b, locations = match.groups()
                pending = dict(season=f'{int(year)-1}-{int(year)%100:02d}', page=page,
                    team1=first.strip(), team2=second.strip(), score1=int(a), score2=int(b),
                    host=re.findall(r'\(([^)]*)\)', locations)[-1].strip(), mvps=[], games=[], raw=line.strip())
            elif re.match(r'^\s*\d{4}—', line):
                if pending:
                    yield pending
                pending = None
            if pending:
                game = re.match(r'^\s*(Semifinals|Game \d+):\s*(.+?) (\d+), (.+?) (\d+)\b', line)
                if game:
                    stage, home, a, away, b = game.groups()
                    pending['games'].append(dict(stage=stage,home=home,away=away,score1=int(a),score2=int(b),raw=line.strip()))
                award = line[mvp_column:].strip()
                name = award.split(',', 1)[0].strip()
                if ',' in award and re.fullmatch(r"[A-Za-z .’'\-]+", name):
                    pending['mvps'].append(name)
                    if not match:
                        pending['raw'] += '\n' + award
        if pending:
            yield pending


def parse_champion_caption(text):
    """Named people in the official champion photo, with staff kept separate."""
    heading = re.search(r'(\d{4}-\d{2}) NBA CHAMPION ([^\n]+)', text)
    if not heading:
        return
    caption = re.split(r'\n(?:FINAL STANDINGS|TEAM STATISTICS)\b', text[heading.end():].strip(), maxsplit=1)[0].split('\n\n', 1)[0]
    if not re.search(r'(?:Row|Standing|Seated|From Left).*:', caption):
        return
    sections = re.split(r'(?:Front|Middle|Back|Second|Third|Fourth) Row\s*\([^)]*\):|From Left:|Standing:|Seated:|\.?\s*Not pictured:', caption)
    for section in sections:
        staff_list = False
        for token in re.split(r',|\s+and\s+', ' '.join(section.split())):
            raw = token.strip().rstrip('.')
            if not raw:
                continue
            if re.search(r'\b(?:Coaches|Trainers|Managers)\b', raw):
                staff_list = True
            if staff_list:
                continue  # Never infer where a collective staff list ends.
            if re.search(r'\b(?:Head Coach|Assistant Coach|Trainer|Manager)\b', raw):
                continue  # An individually titled staff member does not hide following players.
            name = re.sub(r'^(?:Captain|Player/Coach|Player-Coach)\s+', '', raw)
            yield heading[1], heading[2].strip(), name, raw, caption


def import_series(db, records, digest, stamp):
    """Only uniquely dated opponents and an explicitly named winner are accepted."""
    counts = Counter()
    seen = set()
    for row in records:
        season = row['season']
        teams = [dict(r) for r in db.execute('SELECT * FROM archive_team_season_identity WHERE season=?',(season,))]
        opponents = []
        for name in (row['team1'], row['team2']):
            found = [r for r in teams if norm(r['team_name']).startswith(norm(name)) or norm(r['team_name'])==norm(name)]
            if len(found)!=1:
                opponents=[]
                break
            opponents.append(found[0])
        winners = [r for r in opponents if norm(r['team_name']).endswith(norm(row['winner'])) or norm(r['team_name'])==norm(row['winner'])]
        # Some old reviews name the winning city, rather than its nickname.
        if not winners:
            winners = [r for r in opponents if norm(r['team_name']).startswith(norm(row['winner']))]
        header=row['round_header']
        if 'NBA FINALS' in header:
            order, slug, title = 4, 'finals', 'NBA Finals'
        elif 'CONFERENCE FINALS' in header or 'DIVISION FINALS' in header or header.strip() in ('FINALS','FINALS FINALS'):
            order,slug,title=3,'conf_finals','Conference Finals'
        elif 'SEMIFINAL' in header:
            order,slug,title=2,'semis','Conference Semifinals' if int(season[:4])>=1970 else 'Semifinals'
        elif 'FIRST ROUND' in header or 'QUARTERFINAL' in header:
            order,slug,title=1,'round1','First Round' if int(season[:4])>=1970 else 'Quarterfinals'
        else:
            opponents=[]
        key=row['raw']
        if len(opponents)!=2 or len(winners)!=1:
            db.execute('INSERT OR IGNORE INTO guide_import_issues VALUES(?,?,?,?,?)',
                ('playoffs',season,key,'Opponents, winner or historical round are not uniquely resolved',key))
            counts['series_unresolved']+=1
            continue
        a,b=opponents
        conf=a['conference'] if a['conference']==b['conference'] else ''
        if order!=4 and conf in ('East','West', 'Central'):
            title=f'{conf} {title}'
        winner=winners[0]['team_tricode']
        loser=b['team_tricode'] if winner==a['team_tricode'] else a['team_tricode']
        # Score is always winner-first, including best-of-three and best-of-five.
        identity=(season, frozenset((a['team_tricode'],b['team_tricode'])))
        if identity in seen:
            continue
        seen.add(identity)
        old=db.execute('SELECT * FROM historical_playoffs_series WHERE season=? AND ((team_home_tri=? AND team_away_tri=?) OR (team_home_tri=? AND team_away_tri=?))',
            (season,a['team_tricode'],b['team_tricode'],b['team_tricode'],a['team_tricode'])).fetchall()
        if old and any(r['winner_tri']!=winner or r['score']!=row['score'] for r in old):
            db.execute('INSERT OR IGNORE INTO guide_import_issues VALUES(?,?,?,?,?)',
                ('playoffs',season,key,'Series result conflicts with accepted game archive; retained for review',key))
            counts['series_conflicts']+=1
            continue
        if not old:
            db.execute('INSERT INTO historical_playoffs_series(season,round_slug,round_name,round_order,team_home_tri,team_away_tri,score,winner_tri) VALUES(?,?,?,?,?,?,?,?)',
                (season,slug,title,order,winner,loser,row['score'],winner))
        else:
            for r in old:
                db.execute('UPDATE historical_playoffs_series SET round_slug=?,round_name=?,round_order=? WHERE id=?',(slug,title,order,r['id']))
        db.execute('INSERT OR IGNORE INTO guide_import_evidence VALUES(?,?,?,?,?,?,?,?,?,?)',
            ('playoffs',season,'|'.join(sorted((winner,loser)))+'|'+hashlib.sha256((row.get('source_url', SOURCE_URL)+key+header).encode()).hexdigest()[:16],row['page'],key,row.get('source_url', SOURCE_URL),row.get('source_sha256', digest),stamp,
             'Explicit dated series result; source round heading; winner-first score; uniquely mapped opponents',json.dumps(row,ensure_ascii=False)))
        counts['series']+=1
    return counts


def import_guide(database, pdf, pages_path, tables_path, series_path=None):
    with Path(pdf).open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    if digest != EXPECTED_HASH:
        raise ValueError('Unreviewed official guide PDF hash')
    pages = json.loads(Path(pages_path).read_text(encoding='utf-8'))
    tables = json.loads(Path(tables_path).read_text(encoding='utf-8'))
    db = sqlite3.connect(database)
    db.row_factory = sqlite3.Row
    stamp = datetime.now(timezone.utc).isoformat()
    db.executescript('''
      CREATE TABLE IF NOT EXISTS guide_import_evidence(
        section TEXT, season TEXT, record_key TEXT, page_index INTEGER,
        source_row TEXT, source_url TEXT, source_sha256 TEXT, fetched_at TEXT,
        rule TEXT, values_json TEXT, PRIMARY KEY(section,season,record_key));
      CREATE TABLE IF NOT EXISTS guide_import_issues(
        section TEXT, season TEXT, record_key TEXT, reason TEXT, source_row TEXT,
        PRIMARY KEY(section,season,record_key,reason));
      CREATE TABLE IF NOT EXISTS historical_team_catalog(
        internal_id INTEGER PRIMARY KEY, nba_team_id INTEGER, historical_name TEXT UNIQUE);
      CREATE TABLE IF NOT EXISTS archive_season_coaches(
        season TEXT PRIMARY KEY, coach_name TEXT, team_name TEXT);
      CREATE TABLE IF NOT EXISTS archive_team_groups(
        season TEXT, team_id INTEGER, conference TEXT, division TEXT,
        PRIMARY KEY(season,team_id));
    ''')
    counts = Counter()

    def issue(section, season, key, reason, raw):
        db.execute('INSERT OR IGNORE INTO guide_import_issues VALUES(?,?,?,?,?)',
                   (section,season,str(key),reason,raw))
        counts['unresolved'] += 1

    def evidence(section, season, key, page, raw, values, rule):
        previous = db.execute('SELECT values_json FROM guide_import_evidence WHERE section=? AND season=? AND record_key=?',
                              (section,season,str(key))).fetchone()
        if previous and json.loads(previous[0]) != values:
            raise ValueError(f'Changed transformation {section}/{season}/{key}')
        db.execute('INSERT OR IGNORE INTO guide_import_evidence VALUES(?,?,?,?,?,?,?,?,?,?)',
            (section,season,str(key),page,raw,SOURCE_URL,digest,stamp,rule,json.dumps(values,ensure_ascii=False)))

    official_names = {r['abbreviation']: r['full_name'] for r in db.execute('SELECT abbreviation,full_name FROM teams')}
    for index, text in enumerate(pages):
        title = re.search(r'(\d{4}-\d{2}) NBA CHAMPION', text)
        if not title:
            continue
        season = title[1]
        year = int(season[:4])+1
        source = [dict(r) for r in db.execute("SELECT * FROM bref_team_summaries WHERE season=? AND lg IN ('NBA','BAA') AND abbreviation NOT IN ('NA','')",(str(year),))]
        for row in parse_standings(text, season):
            # City labels must agree with the independent dated team table AND W/L.
            matches = [r for r in source if (norm(r['abbreviation'])==norm(row['label']) or norm(r['team']).startswith(norm(row['label'])) or norm(r['team'])==norm(official_names.get(row['label'], '---')))
                       and int(r['w'])==row['wins'] and int(r['l'])==row['losses']]
            if len(matches)!=1:
                issue('standings',season,row['label'],'Dated name/results mapping is not unique',row['raw'])
                continue
            db.execute('DELETE FROM guide_import_issues WHERE section=? AND season=? AND record_key=?',('standings',season,row['label']))
            match = matches[0]
            identity = db.execute('SELECT * FROM archive_team_season_identity WHERE season=? AND team_tricode=?',
                                 (season,match['abbreviation'])).fetchone()
            if identity:
                ident = identity['team_id']
            else:
                # Stable names, not current NBA membership; collision fails closed.
                ident = -int(hashlib.sha256(match['team'].encode()).hexdigest()[:8],16)-1
                old = db.execute('SELECT historical_name FROM historical_team_catalog WHERE internal_id=?',(ident,)).fetchone()
                if old and old[0]!=match['team']:
                    raise ValueError('Historical ID collision')
                db.execute('INSERT OR IGNORE INTO historical_team_catalog VALUES(?,NULL,?)',(ident,match['team']))
                db.execute('INSERT INTO archive_team_season_identity VALUES(?,?,?,?,?,?,?)',
                    (season,ident,match['team'],match['abbreviation'],row['conference'],SOURCE_URL,digest))
            db.execute('INSERT OR REPLACE INTO archive_team_groups VALUES(?,?,?,?)',
                       (season,ident,row['conference'],row['division']))
            db.execute('UPDATE archive_team_season_identity SET conference=? WHERE season=? AND team_id=?',
                       (row['conference'],season,ident))
            old = db.execute('SELECT * FROM historical_standings WHERE season=? AND team_id=?',(season,ident)).fetchone()
            if old and (old['wins']!=row['wins'] or old['losses']!=row['losses']):
                issue('standings',season,ident,'Conflicting accepted W/L; retained old record',row['raw'])
                continue
            values = [row[k] for k in ('conference','wins','losses','win_pct','games_back','streak','l10')]
            if old:
                db.execute('UPDATE historical_standings SET conference=?,wins=?,losses=?,win_pct=?,games_back=?,streak=?,l10=? WHERE id=?',(*values,old['id']))
            else:
                db.execute('INSERT INTO historical_standings(season,team_id,team_name,abbreviation,conference,wins,losses,win_pct,games_back,streak,l10) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                    (season,ident,match['team'],match['abbreviation'],*values))
            evidence('standings',season,ident,index,row['raw'],dict(row,team_id=ident),
                     'Official dated division -> season conference; exact dated code/city and independently agreeing W/L; no inferred playoff seed')
            counts['standings'] += 1

    # Cropping isolates parallel columns; do not parse merged names from layout text.
    players = {}
    for r in db.execute('SELECT id,full_name,position FROM players'):
        players.setdefault(norm(r['full_name']), []).append(dict(r))
    for final in db.execute('SELECT * FROM archive_official_finals').fetchall():
        dated = [dict(row) for row in db.execute('SELECT * FROM archive_team_season_identity WHERE season=?', (final['season'],))]
        for role in ('champion', 'runner_up'):
            found = [team for team in dated if norm(team['team_name']) == norm(final[role+'_name'])]
            if len(found) == 1 and final[role+'_team_id'] is None:
                db.execute(f'UPDATE archive_official_finals SET {role}_team_id=? WHERE season=?', (found[0]['team_id'],final['season']))
                evidence('final_identity',final['season'],role,None,final[role+'_name'],
                         [found[0]['team_id'],found[0]['team_name']], 'Exact dated accepted finalist name -> stable internal identity; not an API ID')
    for page_index, text in enumerate(pages):
        for season, team_name, name, raw, caption in parse_champion_caption(text):
            final = db.execute("SELECT * FROM archive_official_finals WHERE season=? AND status='accepted'", (season,)).fetchone()
            if not final or norm(final['champion_name']) != norm(team_name) or final['champion_team_id'] is None:
                continue
            people = players.get(norm(name), [])
            if len(people) != 1:
                continue  # Staff titles and ambiguous people are never stripped/guessed.
            person = people[0]
            old = db.execute('SELECT team_id FROM historical_champion_rosters WHERE season=? AND player_id=?', (season,person['id'])).fetchone()
            if old and old['team_id'] != final['champion_team_id']:
                issue('champion_roster',season,person['id'],'Conflicting accepted champion club',raw)
                continue
            if not old:
                db.execute('INSERT INTO historical_champion_rosters(season,champion_year,team_id,team_name,player_id,player_name) VALUES(?,?,?,?,?,?)',
                    (season,str(int(season[:4])+1),final['champion_team_id'],final['champion_name'],person['id'],person['full_name']))
            evidence('champion_roster',season,person['id'],page_index,caption,
                     [person['id'],person['full_name'],final['champion_team_id']],
                     'Explicit named player in official NBA champion team photograph; unique full-name catalogue match; staff titles retained/excluded; not inferred from regular-season appearances')
            counts['champion_roster'] += 1
    for page, award in ((108,'all_nba'),(115,'all_rookie'),(119,'all_defensive')):
        for column in tables[str(page)]['thirds']:
            for season, team_num, name, team, raw in parse_honors(column):
                if season!='2025-26':
                    continue
                matches = players.get(norm(name),[])
                teams = [dict(r) for r in db.execute('SELECT * FROM archive_team_season_identity WHERE season=?',(season,))
                         if norm(r['team_name']).startswith(norm(team))]
                if len(matches)!=1 or len(teams)!=1:
                    issue(award,season,name,'Player or dated club is not uniquely matched',raw)
                    continue
                player, club = matches[0],teams[0]
                values = (award,season,team_num,player['position'] or '—',player['id'],player['full_name'],club['team_tricode'])
                old = db.execute('SELECT * FROM historical_honors_rosters WHERE award_type=? AND season=? AND player_id=?',
                                 (award,season,player['id'])).fetchone()
                if old and (old['team_num']!=team_num or old['team_tri']!=club['team_tricode']):
                    issue(award,season,name,'Conflicting honor retained for review',raw)
                    continue
                if not old:
                    db.execute('INSERT INTO historical_honors_rosters(award_type,season,team_num,position,player_id,player_name,team_tri) VALUES(?,?,?,?,?,?,?)',values)
                evidence(award,season,player['id'],page,raw,list(values),'Explicit selected team; unique normalized player name and dated club')
                counts[award] += 1
    db.execute('''CREATE TABLE IF NOT EXISTS archive_scoring_leaders(
        season TEXT PRIMARY KEY,player_id INTEGER,player_name TEXT,ppg REAL,
        source_url TEXT,source_sha256 TEXT,source_row TEXT,fetched_at TEXT,rule TEXT)''')
    points_season = None
    for page_index, text in enumerate(pages):
        heading = re.search(r'(\d{4}-\d{2}) Review:\s*([^\n]+)', text)
        if heading:
            points_season = heading[1] if heading[2].strip() == 'Regular Season' else None
        if not points_season or 'INDIVIDUAL LEADERS' not in text:
            continue
        block = text.split('INDIVIDUAL LEADERS', 1)[1]
        lines = block.splitlines()
        if not any(re.search(r'\bPOINTS\b', line) for line in lines[:4]) or not any('AVG' in line for line in lines[:5]):
            continue
        recipient = next((line.strip() for line in lines if ',' in line and line.strip()[0].isalpha()
                          and not line.strip().startswith(('POINTS', 'ASSIST', 'REBOUND'))), '')
        leader = re.match(r'^([^,]+),\D+?(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+\.\d+)\b', recipient)
        if not leader:
            continue
        season, name, ppg = points_season, leader[1].strip(), float(leader[6])
        if name.startswith(('POINTS', 'ASSIST', 'REBOUND')) or int(leader[2]) == 0 or abs(int(leader[5])/int(leader[2]) - ppg) > .051:
            continue
        found = players.get(norm(name), [])
        person = found[0] if len(found) == 1 else None
        old = db.execute('SELECT player_name,ppg FROM archive_scoring_leaders WHERE season=?', (season,)).fetchone()
        if old and (norm(old['player_name']) != norm(name) or old['ppg'] != ppg):
            issue('scoring', season, name, 'Official guide and selected scoring source conflict; retained for review', recipient)
            continue
        db.execute('INSERT OR IGNORE INTO archive_scoring_leaders VALUES(?,?,?,?,?,?,?,?,?)',
            (season, person['id'] if person else None, person['full_name'] if person else name, ppg,
             SOURCE_URL, digest, recipient, stamp,
             'First entry in explicit official Individual Leaders POINTS/AVG table; not maximum of unqualified player rows'))
        evidence('scoring', season, 'leader', page_index, recipient, [name, ppg],
                 'Explicit official qualified points-average leaders table, first entry')
        counts['scoring'] += 1
    db.execute('''CREATE TABLE IF NOT EXISTS archive_all_star_metadata(
        season TEXT PRIMARY KEY,host_city TEXT,status TEXT)''')
    db.execute('''CREATE TABLE IF NOT EXISTS archive_all_star_mvp_selection(
        season TEXT PRIMARY KEY,recipient_names_json TEXT,player_id INTEGER,status TEXT)''')
    for result in parse_all_star_results(pages):
        season = result['season']
        def label(name):
            return name + ' All-Stars' if name in ('East', 'West') else 'Team ' + name
        first, second = label(result['team1']), label(result['team2'])
        old = db.execute('SELECT * FROM historical_all_star_games WHERE season=?', (season,)).fetchall()
        if len(old) > 1:
            issue('all_star', season, 'result', 'Multiple accepted game records', result['raw'])
            continue
        # The modern tournament has several games and already uses its source's
        # real team names. Compare its final score without relabeling rosters.
        if old and sorted((old[0]['team_1_score'], old[0]['team_2_score'])) != sorted((result['score1'], result['score2'])):
            issue('all_star', season, 'result', 'Conflicting accepted result', result['raw'])
            continue
        mvp_name = ' / '.join(result['mvps'])
        matched = players.get(norm(mvp_name), []) if len(result['mvps']) == 1 else []
        mvp_id = matched[0]['id'] if len(matched) == 1 else None
        old_awards = db.execute("SELECT player_name,player_id FROM archive_event_awards WHERE event='all_star_mvp' AND season=?", (season,)).fetchall()
        conflicts = [row for row in old_awards if norm(row['player_name']) not in {norm(name) for name in result['mvps']}]
        known_conflict = any(row['player_id'] for row in conflicts)
        if conflicts:
            issue('all_star_mvp',season,'recipient','Conflicting accepted MVP recipient',result['raw'])
        canonical = []
        if not known_conflict:
            for name in result['mvps']:
                candidates = players.get(norm(name), [])
                person = candidates[0] if len(candidates) == 1 else None
                canonical.append(person['full_name'] if person else name)
                if not any(norm(row['player_name']) == norm(name) for row in old_awards):
                    db.execute('INSERT INTO archive_event_awards VALUES(?,?,?,?,?,?,?,?,?,?)',
                        ('all_star_mvp',season,person['full_name'] if person else name,
                         person['id'] if person else None,'',SOURCE_URL,Path(pdf).name,digest,stamp,
                         'Explicit MVP column including every shared recipient; unique full-name mapping only'))
                evidence('all_star_mvp',season,norm(name),result['page'],result['raw'],[name],
                         'Explicit official MVP recipient; shared award is not collapsed to one player')
                counts['all_star_mvp'] += 1
        db.execute('INSERT OR REPLACE INTO archive_all_star_mvp_selection VALUES(?,?,?,?)',
            (season,json.dumps(canonical,ensure_ascii=False),mvp_id if not known_conflict else None,
             'ambiguous' if known_conflict else 'accepted'))
        evidence('all_star_mvp_selection',season,'recipients',result['page'],result['raw'],
                 [canonical,mvp_id if not known_conflict else None,'ambiguous' if known_conflict else 'accepted'],
                 'Explicit guide recipients and unique full-name catalogue IDs; unmatched older aliases remain unresolved, never merged by nickname; known conflicting identities block publication')
        if not old:
            db.execute('INSERT INTO historical_all_star_games(season,host_city,team_1_name,team_2_name,team_1_score,team_2_score,mvp_name,mvp_player_id) VALUES(?,?,?,?,?,?,?,?)',
                (season,result['host'],first,second,result['score1'],result['score2'],mvp_name,mvp_id))
        db.execute('INSERT OR IGNORE INTO archive_all_star_metadata VALUES(?,?,?)', (season,result['host'],'played'))
        if result['games'] and not db.execute('SELECT 1 FROM archive_all_star_results WHERE season=?', (season,)).fetchone():
            games = result['games'] + [dict(stage='Final', home=result['team1'],away=result['team2'],score1=result['score1'],score2=result['score2'],raw=result['raw'])]
            for number, game in enumerate(games, 1):
                db.execute('INSERT INTO archive_all_star_results VALUES(?,?,?,?,?,?,?)',
                    (season,f'guide:{season}:{number}',game['stage'],game['home'],game['away'],game['score1'],game['score2']))
                evidence('all_star_games',season,str(number),result['page'],game['raw'],game,
                         'Explicit official tournament game result; source names preserved; internal key never sent to API')
        evidence('all_star',season,'result',result['page'],result['raw'],{key:value for key,value in result.items() if key != 'games'},
                 'Explicit official game result and MVP column; continuation rows retain shared MVPs; no inferred participant roles')
        counts['all_star'] += 1
    if '1999—No game played' in pages[154]:
        db.execute('INSERT OR IGNORE INTO archive_all_star_metadata VALUES(?,?,?)', ('1998-99',None,'asg_cancelled_lockout'))
        evidence('all_star','1998-99','status',154,'1999—No game played', ['asg_cancelled_lockout'],
                 'Official result table explicitly reports no game in the lockout year')
    for column in tables['99']['thirds']:
        block = column.split('NBA COACH OF THE YEAR',1)[-1].split('NBA ROOKIE OF THE YEAR',1)[0]
        # Headers span columns; crop text may split header. Use vertical block from full layout if necessary.
        for m in re.finditer(r'(\d{4}-\d{2})\s+[\u2014\uFFFD]\s+([^,\n]+),\s*([^\n]+)',block):
            season,name,team=m.groups()
            if int(season[:4])<1962:
                continue
            # Crop includes MVP above when its heading is outside this column;
            # require the recipient row to be between the actual coach block bounds.
            full = pages[99].split('NBA COACH OF THE YEAR',1)[1].split('NBA ROOKIE OF THE YEAR',1)[0]
            if norm(season+name) not in norm(full):
                continue
            name = name.replace('�', "'").strip()
            db.execute('INSERT OR REPLACE INTO archive_season_coaches VALUES(?,?,?)',(season,name,team.strip()))
            evidence('coach',season,'coach',99,m[0],[name,team.strip()], 'Explicit Coach of the Year recipient; not a player identifier')
            counts['coach'] += 1
    if series_path:
        parsed = list(parse_guide_series(tables))
        counts.update(import_series(db,parsed,digest,stamp))
        db.execute('''CREATE TABLE IF NOT EXISTS guide_series_exclusions(
            season TEXT,team1 TEXT,team2 TEXT,source_sha256 TEXT,reason TEXT,
            evidence_json TEXT,fetched_at TEXT,PRIMARY KEY(season,team1,team2))''')
        current_rows = {(r['season'], r['raw'], r['round_header']) for r in parsed}
        complete = {}
        for record in db.execute("SELECT * FROM guide_import_evidence WHERE section='playoffs' AND source_sha256=?", (digest,)):
            values = json.loads(record['values_json'])
            if (record['season'], values['raw'], values['round_header']) in current_rows:
                pair = tuple(sorted(record['record_key'].split('|')[:2]))
                complete.setdefault(record['season'], set()).add(pair)
        for season, pairs in complete.items():
            # The sixteen-team bracket has fifteen series. A complete explicit
            # guide list can disprove an extra opponent from a conflicting recap.
            if season < '1983-84' or len(pairs) != 15:
                continue
            for record in db.execute('SELECT * FROM historical_playoffs_series WHERE season=?', (season,)).fetchall():
                pair = tuple(sorted((record['team_home_tri'], record['team_away_tri'])))
                if pair not in pairs:
                    db.execute('INSERT OR IGNORE INTO guide_series_exclusions VALUES(?,?,?,?,?,?,?)',
                        (season, *pair, digest, 'Opponent absent from complete fifteen-series official guide bracket; conflicting recap retained',
                         json.dumps(dict(record),ensure_ascii=False), stamp))
                    counts['series_excluded'] += 1
    db.execute('''CREATE TABLE IF NOT EXISTS archive_playoff_group_games(
        season TEXT,date TEXT,group_name TEXT,team_1 TEXT,team_2 TEXT,
        score_1 INTEGER,score_2 INTEGER,status TEXT,source_sha256 TEXT,
        PRIMARY KEY(season,date,team_1,team_2))''')
    for page_index, text in enumerate(pages):
        if not re.search(r'ROUND\s+ROBIN', text):
            continue
        title = re.search(r'(\d{4}-\d{2}) Review', text)
        if not title:
            continue
        season = title[1]
        block = text.split('ROUND ROBIN', 1)[1].split('\n', 1)[1]
        block = re.split(r'\n\s*FINALS', block, maxsplit=1)[0]
        identities = list(db.execute('SELECT team_name,team_tricode FROM archive_team_season_identity WHERE season=?', (season,)))
        for line in block.splitlines():
            for column_index, fragment in enumerate(re.split(r'\s{4,}', line.strip())):
                match = re.fullmatch(r'March (\d+)\s*[—–-]\s*(.+?)\s+(\d+) at (.+?)\s+(\d+)(?: \(OT\))?', fragment.strip())
                canceled = re.fullmatch(r'March (\d+)\s*[—–-]\s*(.+?) at (.+?) \(canceled\)', fragment.strip())
                if not match and not canceled:
                    continue
                day, first, second = (match[1],match[2],match[4]) if match else canceled.groups()
                resolved = []
                for city in (first, second):
                    candidates = {r['team_tricode'] for r in identities if r['team_name'].startswith(city + ' ')}
                    if len(candidates) != 1:
                        break
                    resolved.append(next(iter(candidates)))
                if len(resolved) != 2:
                    issue('playoff_group', season, fragment, 'Dated city mapping is not unique', fragment)
                    continue
                date = f'{int(season[:4])+1}-03-{int(day):02}'
                group = 'Восток' if column_index == 0 else 'Запад'
                values = [season,date,group,*resolved,int(match[3]) if match else None,int(match[5]) if match else None,'played' if match else 'cancelled',digest]
                evidence('playoff_group',season,date+'|'+ '|'.join(resolved),page_index,fragment,values,
                         'Explicit dated round-robin protocol; unique seasonal city identities; canceled game retains NULL scores')
                db.execute('INSERT OR IGNORE INTO archive_playoff_group_games VALUES(?,?,?,?,?,?,?,?,?)',values)
                counts['group_games'] += 1
    db.commit()
    db.close()
    return dict(counts)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--database',required=True)
    parser.add_argument('--pdf',required=True)
    parser.add_argument('--pages',required=True)
    parser.add_argument('--tables',required=True)
    parser.add_argument('--series')
    args=parser.parse_args()
    print(json.dumps(import_guide(args.database,args.pdf,args.pages,args.tables,args.series),ensure_ascii=False))
