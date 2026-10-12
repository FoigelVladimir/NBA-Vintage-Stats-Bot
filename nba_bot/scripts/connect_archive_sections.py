"""Materialize application sections from the selected archives, without network.

Run against an offline SQLite backup first. All output facts retain field-level
evidence; ambiguous identities are recorded rather than synthesized.
"""
import argparse
from collections import defaultdict, Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys


def season(year):
    year = int(year)
    return f"{year-1}-{year % 100:02d}"


def number(value):
    if value is None or str(value).strip() in ('', 'NA', 'nan', 'None'):
        return None
    return float(value)


def normalized(value):
    text=re.sub(r'^ft\.?\s+', 'fort ',str(value).lower())
    return re.sub(r'[^a-z0-9]', '',text)


def game_season_year(row):
    ident=str(row['game_id']).lstrip('0')
    if re.fullmatch(r'[234]\d{7}',ident):
        yy=int(ident[1:3]); year=(1900 if yy>=46 else 2000)+yy+1
        if abs(year-row['season_end_year'])<=1: return year
    return row['season_end_year']


def connect_sections(path, metadata_path=None):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    stamp = datetime.now(timezone.utc).isoformat()
    identity_origins, conference_origins = {}, {}
    seen_output, output_keys = defaultdict(set), {}
    # The old model required a numeric rank even when the archive has no rank.
    schema = db.execute("SELECT sql FROM sqlite_master WHERE name='historical_standings'").fetchone()[0]
    if re.search(r'\brank\s+INTEGER\s+NOT NULL',schema,re.I):
        indexes = [r[0] for r in db.execute("SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name='historical_standings' AND sql IS NOT NULL")]
        db.execute('ALTER TABLE historical_standings RENAME TO historical_standings_before_null_rank')
        db.execute(re.sub(r'\brank\s+INTEGER\s+NOT NULL','rank INTEGER',schema,flags=re.I))
        db.execute('INSERT INTO historical_standings SELECT * FROM historical_standings_before_null_rank')
        db.execute('DROP TABLE historical_standings_before_null_rank')
        for index in indexes: db.execute(index)
        db.commit()
    schema=db.execute("SELECT sql FROM sqlite_master WHERE name='team_ratings'").fetchone()[0]
    if re.search(r'\b(?:pace_rank|ortg_rank|drtg_rank)\s+INTEGER\s+NOT NULL',schema,re.I):
        indexes=[r[0] for r in db.execute("SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name='team_ratings' AND sql IS NOT NULL")]
        db.execute('ALTER TABLE team_ratings RENAME TO team_ratings_before_null_rank')
        db.execute(re.sub(r'\b(pace_rank|ortg_rank|drtg_rank)\s+INTEGER\s+NOT NULL',r'\1 INTEGER',schema,flags=re.I))
        db.execute('INSERT INTO team_ratings SELECT * FROM team_ratings_before_null_rank')
        db.execute('DROP TABLE team_ratings_before_null_rank')
        for index in indexes: db.execute(index)
        db.commit()
    db.executescript('''
      CREATE TABLE IF NOT EXISTS section_import_evidence(
        target_table TEXT, target_key TEXT, field TEXT, value_json TEXT,
        source_table TEXT, source_rows_json TEXT, source_file TEXT,
        source_sha256 TEXT, rule TEXT, PRIMARY KEY(target_table,target_key,field));
      CREATE TABLE IF NOT EXISTS section_import_issues(
        section TEXT, season TEXT, source_key TEXT, reason TEXT,
        PRIMARY KEY(section,season,source_key,reason));
      CREATE TABLE IF NOT EXISTS archive_team_season_identity(
        season TEXT, team_id INTEGER, team_name TEXT, team_tricode TEXT,
        conference TEXT, source_file TEXT, source_sha256 TEXT,
        PRIMARY KEY(season,team_tricode));
      CREATE TABLE IF NOT EXISTS historical_season_awards(
        season TEXT, award TEXT, player_id INTEGER, player_name TEXT,
        PRIMARY KEY(season,award,player_name));
      CREATE TABLE IF NOT EXISTS archive_all_star_selections(
        season TEXT, team_name TEXT, player_id INTEGER, player_name TEXT,
        replaced INTEGER, PRIMARY KEY(season,team_name,player_name));
      CREATE TABLE IF NOT EXISTS archive_all_star_results(
        season TEXT, game_id TEXT, stage TEXT, team_home TEXT, team_away TEXT,
        home_score INTEGER, away_score INTEGER, PRIMARY KEY(season,game_id));
      CREATE TABLE IF NOT EXISTS section_import_coverage(
        section TEXT, season TEXT, source_rows INTEGER, imported_rows INTEGER,
        unresolved_rows INTEGER, status TEXT, PRIMARY KEY(section,season));
    ''')
    db.execute('DELETE FROM section_import_issues')
    db.execute("DELETE FROM section_import_evidence WHERE value_json='\"\"'")

    def issue(section, year, key, reason):
        db.execute('INSERT OR IGNORE INTO section_import_issues VALUES(?,?,?,?)',
                   (section, season(year), str(key), reason))

    def evidence(table, key, values, source, rule):
        ids = source.get('source_rows', [source.get('source_row')])
        for field, value in values.items():
            if value is not None and value != '':
                db.execute('INSERT OR REPLACE INTO section_import_evidence VALUES(?,?,?,?,?,?,?,?,?)',
                    (table, str(key), field, json.dumps(value, ensure_ascii=False),
                     source.get('source_table', ''), json.dumps(ids), source.get('source_file', ''),
                     source.get('source_sha256', ''), rule))

    def insert(table, key_fields, values, source, rule):
        key = '|'.join(str(values[k]) for k in key_fields)
        seen_output[table].add(key)
        output_keys[table]=key_fields
        where = ' AND '.join(f'"{k}"=?' for k in key_fields)
        existing = db.execute(f'SELECT * FROM "{table}" WHERE {where}',
                              tuple(values[k] for k in key_fields)).fetchone()
        if existing is None:
            fields = list(values)
            db.execute(f'INSERT INTO "{table}" ({",".join(fields)}) VALUES({",".join("?" for _ in fields)})',
                       tuple(values.values()))
        else:
            # A repeat must not overwrite a subsequent API/user correction.
            for field, value in values.items():
                if field not in ('fetched_at', 'updated_at') and existing[field] != value:
                    old = db.execute('SELECT value_json FROM section_import_evidence WHERE target_table=? AND target_key=? AND field=?',
                                     (table,key,field)).fetchone()
                    owned = db.execute('SELECT 1 FROM section_import_evidence WHERE target_table=? AND target_key=? LIMIT 1',(table,key)).fetchone()
                    if (old is None and not (owned and existing[field] in (None,''))) or (old is not None and json.loads(old[0]) != existing[field]):
                        raise ValueError(f'Conflicting output {table}/{key}/{field}')
                    db.execute(f'UPDATE "{table}" SET "{field}"=? WHERE {where}',
                               (value,*(values[k] for k in key_fields)))
        evidence(table, key, values, source, rule)
        label=values.get('season') or values.get('season_id')
        ident=values.get('team_id') or values.get('champion_team_id')
        if label and ident:
            year=int(label[:4])+1
            origin=identity_origins.get((year,ident))
            field='team_id' if 'team_id' in values else 'champion_team_id'
            if origin: evidence(table,key,{field:ident},origin,'dated Eoin game team identifier')
            origin=conference_origins.get((year,ident))
            if origin and values.get('conference'):
                evidence(table,key,{'conference':values['conference']},origin,'explicit dated playoff conference label')
        if label and values.get('player_id'):
            bref=source.get('bref_player_id') or source.get('player_id')
            if bref:
                if values['player_id'] < 0:
                    subject = dict(db.execute('SELECT * FROM candidate_player WHERE bref_player_id=?', (bref,)).fetchone())
                    evidence(table,key,{'player_id':values['player_id']},
                        dict(source_table='candidate_player',source_rows=[subject['source_row']],
                             source_file=subject['source_file'],source_sha256=subject['source_sha256']),
                        'stable source-qualified identity; proposed official NBA ID not borrowed')
                else:
                    evidence(table,key,{'player_id':values['player_id']},
                        dict(source_table='archive_player_id_crosswalk',source_rows=[bref],
                             source_file=id_asset['artifact_path'],source_sha256=id_asset['sha256']),
                        'explicit source identity; independently verified NBA biography/counting fingerprint; no name-only merge')

    def source(row, table):
        return dict(row, source_table=table)

    def cover(section, year, total, accepted):
        db.execute('INSERT OR REPLACE INTO section_import_coverage VALUES(?,?,?,?,?,?)',
                   (section, season(year), total, accepted, total-accepted,
                    'complete' if total == accepted else 'partial' if accepted else 'unresolved'))

    players = {r['bref_player_id']: r['nba_person_id'] for r in db.execute(
        "SELECT * FROM archive_player_id_crosswalk WHERE mapping_status='unique_name_candidate'")}
    id_asset=dict(db.execute("SELECT * FROM source_assets WHERE source_id='eoin_v515' AND artifact_path LIKE '%PlayerStatistics%' LIMIT 1").fetchone())
    period_players = defaultdict(set)
    for r in db.execute("SELECT * FROM candidate_player_identity_crosswalk WHERE match_status='unique_name_candidate'"):
        period_players[(int(r['season_end_year']), r['bref_player_id'])].add(int(r['nba_person_id']))

    def player(year, bref):
        from bot.database.archive_identity import resolve_archive_player_id
        return resolve_archive_player_id(db, bref)

    # Exact dated city+nickname from game observations gives team IDs, including
    # defunct clubs. B-Ref abbreviations are matched by full name, not guessed.
    name_ids, conferences = defaultdict(set), defaultdict(set)
    dated_names=defaultdict(set)
    games = [dict(r) for r in db.execute("SELECT * FROM candidate_game_observation WHERE source_id='eoin_v515'")]
    for g in games:
        g['season_end_year']=game_season_year(g)
        raw = json.loads(g['raw_values_json'])
        label = g['source_competition_subtype'] or ''
        conf = 'East' if label.startswith('East') else 'West' if label.startswith('West') else ''
        for side in ('home', 'away'):
            ident = g[side+'_team_id']
            if not ident:
                continue
            ident = int(ident)
            identity_origins.setdefault((g['season_end_year'],ident),g)
            name = ' '.join(filter(None, [raw.get(side+'teamCity'), raw.get(side+'teamName')]))
            dated_names[g['season_end_year']].add((ident,normalized(raw.get(side+'teamCity') or ''),normalized(raw.get(side+'teamName') or '')))
            name_ids[(g['season_end_year'], normalized(name))].add(ident)
            if conf:
                conferences[(g['season_end_year'], ident)].add(conf)
                conference_origins.setdefault((g['season_end_year'],ident),g)
    metadata_names=defaultdict(set)
    metadata_origin=None
    if metadata_path:
        origin=Path(metadata_path)
        with origin.open('rb') as file:
            digest=hashlib.file_digest(file,'sha256').hexdigest()
        if not db.execute("SELECT 1 FROM source_assets WHERE source_id='nbadb_v238' AND sha256=?",(digest,)).fetchone():
            raise ValueError('Team metadata hash is not a selected source asset')
        metadata_origin=dict(source_table='nbadb.team',source_file=origin.name,source_sha256=digest)
        with sqlite3.connect(origin.resolve().as_uri()+'?mode=ro',uri=True) as catalog:
            for ident,name,code,nickname in catalog.execute('SELECT id,full_name,abbreviation,nickname FROM team'):
                metadata_names[(normalized(name),code,normalized(nickname))].add(int(ident))
    team_by_code, team_by_id = {}, {}
    for raw in db.execute("SELECT * FROM bref_team_abbrev WHERE lg IN ('NBA','BAA') AND abbreviation NOT IN ('NA','')"):
        r = dict(raw)
        year = int(r['season'])
        ids = name_ids[(year, normalized(r['team']))]
        if not ids:
            clean=normalized(r['team'])
            # Club nickname and city must both agree. The historical official
            # city may contain a sponsor suffix (Ft. Wayne Zollner); accept only
            # one dated ID, never a nickname-only franchise guess.
            ids={ident for ident,city,nickname in dated_names[year]
                 if city and nickname and clean.endswith(nickname) and clean[:-len(nickname)]
                 and city.startswith(clean[:-len(nickname)])}
        via_metadata=False
        if not ids and metadata_origin:
            # Explicit full name + abbreviation in the selected NBA catalogue
            # must agree with the same ID and nickname observed in this season.
            # This resolves LA/Los Angeles without a timeless franchise guess.
            ids={ident for ident,city,nickname in dated_names[year]
                 if ident in metadata_names[(normalized(r['team']),r['abbreviation'],nickname)]}
            via_metadata=len(ids)==1
        if len(ids) != 1:
            issue('team_identity', year, r['abbreviation'], 'missing_or_ambiguous_exact_dated_name')
            continue
        ident = next(iter(ids))
        cf = conferences[(year, ident)]
        values = dict(season=season(year), team_id=ident, team_name=r['team'],
                      team_tricode=r['abbreviation'], conference=next(iter(cf)) if len(cf) == 1 else '',
                      source_file=r['source_file'], source_sha256=r['source_sha256'])
        insert('archive_team_season_identity', ('season','team_tricode'), values,
               source(r,'bref_team_abbrev'), 'unique dated full name, or matching club nickname and city prefix + Eoin ID')
        if via_metadata:
            evidence('archive_team_season_identity',f"{season(year)}|{r['abbreviation']}",{'team_id':ident},
                dict(metadata_origin,source_rows=[ident]),'exact NBA ID/full name/abbreviation plus same-season Eoin ID/nickname; LA city spelling resolved, no conference inferred')
        team_by_code[(year,r['abbreviation'])] = values
        team_by_id[(year,ident)] = values

    if metadata_path:
        origin = Path(metadata_path)
        with origin.open('rb') as file:
            digest = hashlib.file_digest(file,'sha256').hexdigest()
        known = db.execute("SELECT 1 FROM source_assets WHERE source_id='nbadb_v238' AND sha256=?",(digest,)).fetchone()
        if not known:
            raise ValueError('Team metadata hash is not a selected source asset')
        with sqlite3.connect(origin.resolve().as_uri()+'?mode=ro',uri=True) as catalog:
            catalog.row_factory = sqlite3.Row
            for r in catalog.execute('SELECT * FROM team'):
                values = dict(full_name=r['full_name'], abbreviation=r['abbreviation'])
                db.execute('UPDATE teams SET full_name=?,abbreviation=? WHERE id=?',
                           (*values.values(),int(r['id'])))
                evidence('teams',r['id'],values,dict(source_table='nbadb.team',source_rows=[r['id']],
                    source_file=origin.name,source_sha256=digest),'selected official-derived team identity; no standings copied')

    selected = defaultdict(list)
    for r in db.execute("SELECT * FROM candidate_player_season_stats WHERE league IN ('NBA','BAA') AND team_code!='TOT' AND team_code NOT GLOB '[0-9]*TM' AND games>0"):
        selected[(int(r['season_end_year']),r['bref_player_id'])].append(dict(r))
    counts = defaultdict(lambda: [0,0])
    for (year,bref), entries in selected.items():
        pid = player(year,bref)
        for r in entries:
            counts[year][0] += 1
            team = team_by_code.get((year,r['team_code']))
            if pid is None or team is None:
                issue('appearances',year,f"{bref}/{r['team_code']}",'unresolved_player_or_team_identity')
                continue
            values = dict(season=season(year),season_type='Regular Season',team_id=team['team_id'],
                team_name=team['team_name'],team_tri=r['team_code'],player_id=pid,player_name=r['player_name'],
                games_played=r['games'],points=r['points'],fgm=r['field_goals'],fga=r['field_goal_attempts'],
                ftm=r['free_throws'],fta=r['free_throw_attempts'],source='bref_v56',source_version='connected_sections_v1',
                fetched_at=stamp,coverage_status='partial')
            insert('team_season_appearances',('season','season_type','team_id','player_id'),values,r,
                   'explicit team split totals; TOT excluded; participation does not prove roster membership')
            evidence('team_season_appearances',f"{season(year)}|Regular Season|{team['team_id']}|{pid}",{'player_id':pid},
                dict(source_table='candidate_player_identity_crosswalk',source_rows=[[year,bref]],source_file=id_asset['artifact_path'],source_sha256=id_asset['sha256']),
                'unique normalized name and season crosswalk; global unique-name fallback')
            counts[year][1] += 1
    for year,(total,accepted) in counts.items():
        cover('appearances',year,total,accepted)
    for row in db.execute('SELECT DISTINCT a.player_id,a.season FROM team_season_appearances a LEFT JOIN players p ON p.id=a.player_id WHERE p.id IS NULL').fetchall():
        issue('player_catalogue',int(row['season'][:4])+1,row['player_id'],'archive_identity_known_but_current_status_catalogue_missing')

    types = {'All-NBA':'all_nba','All-BAA':'all_nba','All-Defense':'all_defensive','All-Rookie':'all_rookie'}
    counts = defaultdict(lambda:[0,0])
    for raw in db.execute("SELECT * FROM bref_end_of_season_teams WHERE lg IN ('NBA','BAA')"):
        r=dict(raw)
        if r['type'] not in types:
            continue
        year=int(r['season']); kind=types[r['type']]; counts[(kind,year)][0]+=1
        entries=selected[(year,r['player_id'])]
        codes=sorted({e['team_code'] for e in entries})
        pos = r['position'] if r['position'] not in ('NA','') else '/'.join(sorted({e['position'] for e in entries if e['position']})) or '—'
        pid=player(year,r['player_id'])
        if pid is None:
            issue(kind,year,r['player_id'],'selection_known_player_link_unresolved')
        values=dict(award_type=kind,season=season(year),team_num=int(r['number_tm'][0]),position=pos,
            player_id=pid or 0,player_name=r['player'],team_tri='/'.join(codes) or '—')
        insert('historical_honors_rosters',('award_type','season','team_num','player_name'),values,
               source(r,'bref_end_of_season_teams'),'explicit selection; ID unresolved=0 non-clickable; no box score implied')
        counts[(kind,year)][1]+=1
    for (kind,year),(total,accepted) in counts.items(): cover(kind,year,total,accepted)

    counts=defaultdict(lambda:[0,0])
    for raw in db.execute("SELECT * FROM bref_all_star_selections WHERE lg IN ('NBA','BAA')"):
        r=dict(raw); year=int(r['season']); counts[year][0]+=1
        pid=player(year,r['player_id'])
        values=dict(season=season(year),team_name=r['team'],player_id=pid or 0,player_name=r['player'],replaced=int(r['replaced']=='TRUE'))
        insert('archive_all_star_selections',('season','team_name','player_name'),values,source(r,'bref_all_star_selections'),
               'selected participant; starter/reserve and game participation unknown; replaced preserved')
        if pid is None: issue('all_star',year,r['player_id'],'selection_known_player_link_unresolved')
        counts[year][1]+=1
    for year,(total,accepted) in counts.items(): cover('all_star',year,total,accepted)
    for g in games:
        if g['source_competition_label']!='All-Star Game' or not str(g['source_competition_subtype']).startswith('All-Star'):
            continue
        raw=json.loads(g['raw_values_json']); year=g['season_end_year']
        if g['home_score'] is None or g['away_score'] is None: continue
        values=dict(season=season(year),game_id=g['game_id'],stage=g['source_competition_subtype'],
            team_home=raw['hometeamName'],team_away=raw['awayteamName'],home_score=int(g['home_score']),away_score=int(g['away_score']))
        insert('archive_all_star_results',('season','game_id'),values,g,'explicit All-Star event results; Rising Stars is a separate event')
        if g['source_competition_subtype']=='All-Star Championship':
            values=dict(season=season(year),game_date=g['game_date'],host_city=raw.get('arenaCity'),arena=raw.get('arenaName'),
                team_1_name=raw['hometeamName'],team_2_name=raw['awayteamName'],team_1_score=int(g['home_score']),team_2_score=int(g['away_score']),
                mvp_name=None,mvp_player_id=None)
            insert('historical_all_star_games',('season',),values,g,'explicit championship game; MVP not supplied')

    for raw in db.execute("SELECT * FROM bref_player_award_shares WHERE winner='TRUE' AND award LIKE 'nba %'"):
        r=dict(raw); year=int(r['season'])
        values=dict(season=season(year),award=r['award'][4:],player_id=player(year,r['player_id']),player_name=r['player'])
        insert('historical_season_awards',('season','award','player_name'),values,source(r,'bref_player_award_shares'),
               'explicit winner=TRUE; voting participation is not an award')

    per_game={(int(r['season']),r['abbreviation']):dict(r) for r in db.execute("SELECT * FROM bref_team_stats_per_game WHERE lg IN ('NBA','BAA')")}
    opponents={(int(r['season']),r['abbreviation']):dict(r) for r in db.execute("SELECT * FROM bref_opponent_stats_per_game WHERE lg IN ('NBA','BAA')")}
    rating_groups=defaultdict(list)
    counts=defaultdict(lambda:[0,0])
    for raw in db.execute("SELECT * FROM bref_team_summaries WHERE lg IN ('NBA','BAA')"):
        r=dict(raw); year=int(r['season']); code=r['abbreviation']
        if code in ('NA',''): continue
        counts[year][0]+=1
        team=team_by_code.get((year,code)); own=per_game.get((year,code),{}); opp=opponents.get((year,code),{})
        if team:
            cf=team['conference']; w=number(r['w']); loss=number(r['l'])
            if w is not None and loss is not None:
                # No conference/rank is invented for clubs without dated evidence.
                values=dict(season=season(year),conference=cf,rank=None,team_id=team['team_id'],team_name=r['team'],abbreviation=code,
                    wins=int(w),losses=int(loss),win_pct=w/(w+loss) if w+loss else 0,games_back='—',streak='N/A',l10='N/A',
                    points_pg=number(own.get('pts_per_game')),opp_points_pg=number(opp.get('opp_pts_per_game')))
                insert('historical_standings',('season','team_id'),values,source(r,'bref_team_summaries'),
                       'explicit wins/losses; conference from dated playoff label; rank unknown/null')
                for field,origin,table in [('points_pg',own,'bref_team_stats_per_game'),('opp_points_pg',opp,'bref_opponent_stats_per_game')]:
                    evidence('historical_standings',f"{season(year)}|{team['team_id']}",{field:values[field]},source(origin,table),'explicit per-game points')
        fields=dict(pace=number(r['pace']),ortg=number(r['o_rtg']),drtg=number(r['d_rtg']),net_rating=number(r['n_rtg']),
                    pts_per_game=number(own.get('pts_per_game')),opp_pts_per_game=number(opp.get('opp_pts_per_game')))
        if team is None or any(v is None for v in fields.values()):
            issue('team_ratings',year,code,'identity_or_required_metric_missing')
            continue
        rating_groups[year].append((r,team,fields,own,opp))
    for year,group in rating_groups.items():
        for r,team,fields,own,opp in group:
            ranks={}
            for field in ('pace','ortg','drtg'):
                column={'pace':'pace','ortg':'o_rtg','drtg':'d_rtg'}[field]
                values=[number(x[0]) for x in db.execute(f"SELECT {column} FROM bref_team_summaries WHERE season=? AND lg IN ('NBA','BAA') AND abbreviation NOT IN ('NA','')",(str(year),))]
                ranks[field+'_rank']=(1+sum(v<fields[field] if field=='drtg' else v>fields[field] for v in values)) if all(v is not None for v in values) else None
            values=dict(season=season(year),team_id=team['team_id'],team_name=r['team'],team_abbreviation=r['abbreviation'],
                        **fields,**ranks,is_preseason_empty=0,updated_at=stamp)
            insert('team_ratings',('season','team_id'),values,source(r,'bref_team_summaries'),'explicit ratings; ranks across all source teams, unavailable if the source metric is incomplete')
            for field,origin in [('pts_per_game',own),('opp_pts_per_game',opp)]:
                evidence('team_ratings',f"{season(year)}|{team['team_id']}",{field:fields[field]},
                    source(origin,'bref_team_stats_per_game' if field=='pts_per_game' else 'bref_opponent_stats_per_game'),'explicit points per game')
            counts[year][1]+=1
    for year,(total,accepted) in counts.items(): cover('team_ratings',year,total,accepted)

    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from bot.analytics.rules.era_registry import EraRegistry
    for raw in db.execute("SELECT * FROM bref_team_summaries WHERE lg IN ('NBA','BAA') AND team='League Average'").fetchall():
        r=dict(raw); year=int(r['season']); pg=per_game.get((year,r['abbreviation']),{})
        if number(pg.get('pts_per_game')) is None: continue
        rules=EraRegistry.get_rule_spec(season(year))
        values=dict(season=season(year),pace=number(r['pace']),ortg=number(r['o_rtg']),drtg=number(r['d_rtg']),
            lg_pts=number(pg['pts_per_game']),lg_ts_pct=number(r['ts_percent']),lg_efg_pct=number(r['e_fg_percent']),
            lg_3par=number(r['x3p_ar']),lg_ftr=number(r['f_tr']),rule_flags=rules.rule_flags,
            era_name=rules.era_name,games_per_team=rules.total_scheduled_games,advanced_payload=None)
        insert('season_league_context',('season',),values,source(r,'bref_team_summaries'),
               'explicit League Average; rule capabilities from application era rules')
        evidence('season_league_context',season(year),{'lg_pts':values['lg_pts']},source(pg,'bref_team_stats_per_game'),'explicit League Average PPG')
        rule_file=Path(__file__).resolve().parents[1]/'bot/analytics/rules/era_registry.py'
        evidence('season_league_context',season(year),{k:values[k] for k in ('rule_flags','era_name','games_per_team')},
            dict(source_table='application_era_rules',source_file='bot/analytics/rules/era_registry.py',
                 source_sha256=hashlib.sha256(rule_file.read_bytes()).hexdigest()),'application regulation metadata, not measured league statistics')

    # A series is accepted only with contiguous explicit game numbers and an
    # explicit round label. Early unlabelled playoffs remain unresolved.
    series=defaultdict(dict)
    by_season=defaultdict(list)
    for g in games:
        if g['source_competition_label']=='Playoffs': by_season[g['season_end_year']].append(g)
    inferred_finals={}
    for year,observations in by_season.items():
        last=max(observations,key=lambda g:g['game_date'])
        pair=tuple(sorted([int(last['home_team_id']),int(last['away_team_id'])]))
        members=[g for g in observations if tuple(sorted([int(g['home_team_id']),int(g['away_team_id'])]))==pair]
        other=[g for g in observations if g not in members]
        if members and other and min(g['game_date'] for g in members)>max(g['game_date'] for g in other):
            inferred_finals[year]=pair
    for g in games:
        if g['source_competition_label']!='Playoffs': continue
        year=g['season_end_year']; label=g['source_competition_subtype'] or ''
        raw=json.loads(g['raw_values_json']); match=re.fullmatch(r'(?:Game )?(\d+)(?:\.0)?',str(raw.get('seriesGameNumber','')))
        pair=tuple(sorted([int(g['home_team_id']),int(g['away_team_id'])]))
        if not label and inferred_finals.get(year)==pair: label='NBA Finals'
        if not label or not match:
            issue('playoffs',year,g['game_id'],'round_or_series_game_number_missing'); continue
        series[(year,label,pair)][g['game_id']]=g
    finals={}
    for (year,label,pair),by_id in series.items():
        observations=list(by_id.values()); nums=[]; wins=Counter()
        for g in observations:
            raw=json.loads(g['raw_values_json']); nums.append(int(re.search(r'\d+',str(raw['seriesGameNumber'])).group()))
            if g['home_score'] is None or g['away_score'] is None or g['home_score']==g['away_score']: break
            wins[int(g['home_team_id'] if g['home_score']>g['away_score'] else g['away_team_id'])]+=1
        else:
            winner= max(pair,key=lambda i:wins[i]); loser=next(i for i in pair if i!=winner)
            if sorted(nums)!=list(range(1,len(nums)+1)) or wins[winner] not in (2,3,4) or wins[winner]<=wins[loser]:
                issue('playoffs',year,str(pair),'incomplete_or_nondecisive_series');continue
            # Modern series format is known; earlier rounds are accepted only
            # with 4 wins (unambiguous terminal best-of-seven) until format evidence exists.
            if wins[winner]!=4:
                issue('playoffs',year,str(pair),'terminal_series_format_not_proven');continue
            a=team_by_id.get((year,winner)); b=team_by_id.get((year,loser))
            if a is None or b is None: issue('playoffs',year,str(pair),'team_identity_missing');continue
            slug='finals' if label=='NBA Finals' else 'conf_finals' if 'Finals' in label else 'semis' if 'Semifinals' in label else 'round1' if 'First Round' in label else None
            if slug is None: issue('playoffs',year,str(pair),'unrecognized_round');continue
            values=dict(season=season(year),round_slug=slug,round_name=label,round_order={'round1':1,'semis':2,'conf_finals':3,'finals':4}[slug],
                team_home_tri=a['team_tricode'],team_away_tri=b['team_tricode'],score=f'{wins[winner]}-{wins[loser]}',winner_tri=a['team_tricode'])
            origin=dict(observations[0],source_rows=[g['source_row'] for g in observations])
            insert('historical_playoffs_series',('season','round_name','team_home_tri','team_away_tri'),values,origin,
                   'explicit round or unique terminal pair after all other playoff games; contiguous series numbers; four observed wins; NBA ID season')
            if slug=='finals': finals[year]=(a,b,values['score'],origin)

    years=sorted({int(r[0]) for r in db.execute("SELECT DISTINCT season_end_year FROM candidate_player_season_stats WHERE league IN ('NBA','BAA')")})
    for year in years:
        final=finals.get(year)
        mvp=list(db.execute("SELECT player_name FROM historical_season_awards WHERE season=? AND award='mvp'",(season(year),)))
        values=dict(season_id=season(year),decade=f'{(year-1)//10*10}s',champion_name=final[0]['team_name'] if final else '',
            champion_team_id=final[0]['team_id'] if final else None,runner_up_name=final[1]['team_name'] if final else '',
            finals_score=final[2] if final else '',finals_mvp=None,season_mvp=mvp[0][0] if len(mvp)==1 else None,scoring_leader=None)
        origin=final[3] if final else dict(db.execute('SELECT * FROM candidate_player_season_stats WHERE season_end_year=? AND league IN (\'NBA\',\'BAA\') LIMIT 1',(year,)).fetchone())
        # Store only fields that have evidence; blank navigation metadata is not a fact.
        insert('season_archives',('season_id',),values,origin,'season navigation from archive coverage; final outcome only from accepted series')
        if values['season_mvp']:
            r=dict(db.execute("SELECT * FROM bref_player_award_shares WHERE season=? AND award='nba mvp' AND winner='TRUE'",(str(year),)).fetchone())
            evidence('season_archives',season(year),{'season_mvp':values['season_mvp']},source(r,'bref_player_award_shares'),'explicit winner=TRUE')
        if not final: issue('season_final',year,season(year),'complete_labelled_final_series_not_available')
        for section,table in [('awards','historical_season_awards'),('standings','historical_standings'),('playoffs','historical_playoffs_series'),('all_star_results','archive_all_star_results')]:
            count=db.execute(f'SELECT count(*) FROM {table} WHERE season=?',(season(year),)).fetchone()[0]
            db.execute('INSERT OR REPLACE INTO section_import_coverage VALUES(?,?,?,?,?,?)',
                (section,season(year),count,count,0,'available' if count else 'not_in_archive_or_unresolved'))
        for section in ['all_nba','all_defensive','all_rookie','all_star','team_ratings','appearances']:
            db.execute('INSERT OR IGNORE INTO section_import_coverage VALUES(?,?,?,?,?,?)',
                (section,season(year),0,0,0,'not_in_archive'))
    # Remove only owned outputs superseded by changed transformation rules.
    # Other writers' records and human edits are never silently discarded.
    for table,fields in output_keys.items():
        previous=[r[0] for r in db.execute('SELECT DISTINCT target_key FROM section_import_evidence WHERE target_table=?',(table,))]
        for key in set(previous)-seen_output[table]:
            parts=key.split('|')
            where=' AND '.join(f'"{f}"=?' for f in fields)
            row=db.execute(f'SELECT * FROM "{table}" WHERE {where}',parts).fetchone()
            if row is not None:
                proof=list(db.execute('SELECT field,value_json FROM section_import_evidence WHERE target_table=? AND target_key=?',(table,key)))
                if any(row[p['field']] != json.loads(p['value_json']) for p in proof if p['field'] not in ('fetched_at','updated_at')):
                    raise ValueError(f'Superseded output was edited: {table}/{key}')
                db.execute(f'DELETE FROM "{table}" WHERE {where}',parts)
            db.execute('DELETE FROM section_import_evidence WHERE target_table=? AND target_key=?',(table,key))
    for year in years:
        for section,table in [('awards','historical_season_awards'),('standings','historical_standings'),('playoffs','historical_playoffs_series'),('all_star_results','archive_all_star_results')]:
            count=db.execute(f'SELECT count(*) FROM {table} WHERE season=?',(season(year),)).fetchone()[0]
            db.execute('UPDATE section_import_coverage SET source_rows=?,imported_rows=?,status=? WHERE section=? AND season=?',
                (count,count,'available' if count else 'not_in_archive_or_unresolved',section,season(year)))
    db.commit()
    result={t:db.execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in
            ['archive_team_season_identity','team_season_appearances','historical_honors_rosters','archive_all_star_selections',
             'historical_season_awards','team_ratings','season_league_context','historical_standings','historical_playoffs_series','season_archives','section_import_issues']}
    if db.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('Foreign key check failed')
    db.close()
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',type=Path,required=True)
    parser.add_argument('--team-metadata',type=Path)
    args=parser.parse_args()
    print(json.dumps(connect_sections(args.database,args.team_metadata),ensure_ascii=False))
