"""Build an isolated normalized NBA archive candidate with row provenance.

The output embeds the immutable source layer, then adds canonical observations,
draft rows, a conservative player-ID crosswalk, and field-by-season coverage.
It is not the live bot database and is never wired into runtime by this script.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import re
import shutil
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nba_bot"))
from bot.domain.field_coverage import field_applicability
STAGING = ROOT / "nba_bot" / "data" / "staging"
SOURCE_DB = STAGING / "nba-archive-composition-v2.sqlite"
OUTPUT = STAGING / "nba-archive-app-candidate-v13.sqlite"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def normalize_name(value: str | None) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def number(value: str | None, integer: bool = False):
    if value is None or value.strip() in {"", "NA", "N/A", "—", "–", "null", "None"}:
        return None
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    if integer:
        return int(n) if n.is_integer() else None
    return n


def season_from_date(value: str | None) -> int | None:
    if not value:
        return None
    m = re.match(r"(\d{4})-(\d{2})-\d{2}", value)
    if not m:
        return None
    year, month = map(int, m.groups())
    return year + (1 if month >= 7 else 0)


def season_end_year(value: str | None) -> int | None:
    match=re.fullmatch(r"(\d{4})-(\d{2})", value or "")
    if not match: return None
    start=int(match.group(1))
    return start+1 if int(match.group(2))==(start+1)%100 else None


def season_from_game_id(value: str | None, game_type: str | None) -> int | None:
    """Fallback for date-less preseason rows whose source ID carries start year."""
    kind=re.sub(r"[^a-z]", "", (game_type or "").lower())
    if kind != "preseason" or not value or not re.fullmatch(r"1\d{7,9}", value):
        return None
    short_year=int(value[1:3])
    start_year=(1900+short_year) if short_year>=46 else (2000+short_year)
    return start_year+1


def build(output: Path) -> dict[str, object]:
    if not SOURCE_DB.is_file():
        raise FileNotFoundError(SOURCE_DB)
    if output.exists():
        raise FileExistsError(f"refusing to overwrite existing candidate: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SOURCE_DB, output)
    source_hash = sha256(SOURCE_DB)
    eoin_stats_file = STAGING / "eoinamoore-v515-PlayerStatistics.csv"
    eoin_games_file = STAGING / "eoinamoore-v515-Games.csv"

    db = sqlite3.connect(output)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=DELETE")
    db.execute("PRAGMA synchronous=NORMAL")
    db.executescript("""
      CREATE TABLE candidate_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
      CREATE TABLE candidate_player(
        bref_player_id TEXT PRIMARY KEY, full_name TEXT NOT NULL, position TEXT,
        height_inches INTEGER, weight_pounds INTEGER, birth_date TEXT,
        college TEXT, first_season_end_year INTEGER, last_season_end_year INTEGER,
        source_id TEXT NOT NULL, source_table TEXT NOT NULL,
        source_row INTEGER NOT NULL, source_file TEXT NOT NULL, source_sha256 TEXT NOT NULL
      );
      CREATE TABLE candidate_player_season_stats(
        observation_id INTEGER PRIMARY KEY, season_end_year INTEGER NOT NULL,
        league TEXT NOT NULL, bref_player_id TEXT, player_name TEXT NOT NULL,
        team_code TEXT, position TEXT, games INTEGER, games_started INTEGER,
        minutes INTEGER, field_goals INTEGER, field_goal_attempts INTEGER,
        field_goal_pct REAL, three_pointers INTEGER, three_point_attempts INTEGER,
        three_point_pct REAL, two_pointers INTEGER, two_point_attempts INTEGER,
        two_point_pct REAL, effective_fg_pct REAL, free_throws INTEGER,
        free_throw_attempts INTEGER, free_throw_pct REAL, offensive_rebounds INTEGER,
        defensive_rebounds INTEGER, rebounds INTEGER, assists INTEGER, steals INTEGER,
        blocks INTEGER, turnovers INTEGER, personal_fouls INTEGER, points INTEGER,
        triple_doubles INTEGER, raw_values_json TEXT NOT NULL,
        source_id TEXT NOT NULL, source_table TEXT NOT NULL, source_row INTEGER NOT NULL,
        source_file TEXT NOT NULL, source_sha256 TEXT NOT NULL,
        UNIQUE(source_id, source_table, source_row)
      );
      CREATE TABLE candidate_draft_pick(
        observation_id INTEGER PRIMARY KEY, season_end_year INTEGER NOT NULL,
        league TEXT NOT NULL, overall_pick INTEGER, round_number INTEGER,
        round_pick INTEGER, team_label TEXT, player_name TEXT NOT NULL,
        bref_player_id TEXT, college_or_affiliation TEXT, pick_number_basis TEXT NOT NULL,
        raw_values_json TEXT NOT NULL, source_id TEXT NOT NULL,
        source_table TEXT NOT NULL, source_row INTEGER, source_file TEXT NOT NULL,
        source_sha256 TEXT NOT NULL
      );
      CREATE TABLE candidate_player_identity_crosswalk(
        season_end_year INTEGER NOT NULL, bref_player_id TEXT NOT NULL,
        nba_person_id TEXT NOT NULL, normalized_name TEXT NOT NULL,
        match_status TEXT NOT NULL,
        PRIMARY KEY(season_end_year,bref_player_id,nba_person_id)
      );
      CREATE TABLE candidate_game_player_observation(
        observation_id INTEGER PRIMARY KEY, source_id TEXT NOT NULL,
        source_row INTEGER NOT NULL, season_end_year INTEGER, game_id TEXT,
        game_date TEXT, source_competition_label TEXT, source_competition_subtype TEXT,
        player_id TEXT, player_name TEXT, team_id TEXT, team_name TEXT,
        minutes_raw TEXT, points REAL, assists REAL, rebounds REAL, offensive_rebounds REAL,
        defensive_rebounds REAL, steals REAL, blocks REAL, turnovers REAL,
        personal_fouls REAL, field_goals_made REAL, field_goals_attempted REAL,
        three_pointers_made REAL, three_pointers_attempted REAL,
        free_throws_made REAL, free_throws_attempted REAL, plus_minus REAL,
        raw_values_json TEXT NOT NULL, source_table TEXT NOT NULL,
        source_file TEXT NOT NULL, source_sha256 TEXT NOT NULL,
        UNIQUE(source_id,source_row)
      );
      CREATE TABLE candidate_game_observation(
        observation_id INTEGER PRIMARY KEY, source_id TEXT NOT NULL,
        source_row INTEGER NOT NULL, season_end_year INTEGER, game_id TEXT,
        game_date TEXT, source_competition_label TEXT, source_competition_subtype TEXT,
        home_team_id TEXT, away_team_id TEXT, home_score REAL, away_score REAL,
        raw_values_json TEXT NOT NULL, source_table TEXT NOT NULL,
        source_file TEXT NOT NULL, source_sha256 TEXT NOT NULL,
        UNIQUE(source_id,source_row)
      );
      CREATE TABLE candidate_field_season_coverage(
        source_id TEXT NOT NULL, dataset TEXT NOT NULL,
        season_end_year INTEGER NOT NULL, source_league TEXT NOT NULL,
        field_name TEXT NOT NULL,
        row_count INTEGER NOT NULL, non_null_rows INTEGER NOT NULL,
        null_rows INTEGER NOT NULL, observed_status TEXT NOT NULL,
        applicability_status TEXT NOT NULL DEFAULT 'not_assessed',
        PRIMARY KEY(source_id,dataset,season_end_year,source_league,field_name)
      );
      CREATE TABLE candidate_build_checks(
        check_name TEXT PRIMARY KEY, result TEXT NOT NULL, evidence_json TEXT NOT NULL
      );
      CREATE TABLE candidate_excluded_source_rows(
        source_id TEXT NOT NULL, dataset TEXT NOT NULL, season_end_year INTEGER,
        source_competition_label TEXT NOT NULL, excluded_row_count INTEGER NOT NULL,
        exclusion_reason TEXT NOT NULL, source_file TEXT NOT NULL, source_sha256 TEXT NOT NULL,
        PRIMARY KEY(source_id,dataset,season_end_year,source_competition_label)
      );
    """)
    # This auxiliary layer contains historical preseason season aggregates, which
    # are outside the requested database scope; retain the immutable source file externally.
    db.execute("DROP TABLE IF EXISTS eoin_season_appearances")
    db.execute("DELETE FROM source_tables WHERE source_id='eoin_v515' AND table_name='eoin_season_appearances'")
    db.execute("UPDATE source_catalog SET scope_notes=scope_notes || ' Historical preseason rows are excluded from the application candidate.' WHERE source_id='eoin_v515'")
    excluded=defaultdict(int)
    for season,count,file_hash in db.execute("SELECT season_label,excluded_row_count,source_sha256 FROM source_exclusions WHERE source_id='eoin_v515' AND table_name='eoin_season_appearances'"):
        excluded[("season_appearances",season_end_year(season),"Preseason","eoinamoore-v515-season-appearances.jsonl",file_hash)]+=count
    db.executemany("INSERT INTO candidate_meta VALUES(?,?)", [
        ("build_status", "isolated_application_candidate_not_connected_to_bot"),
        ("source_layer_path", str(SOURCE_DB.relative_to(ROOT))),
        ("source_layer_sha256", source_hash),
        ("season_key", "season_end_year; 1947 means 1946-47"),
        ("game_season_derivation", "date where present; game-ID season prefix used only to bucket excluded date-less preseason rows"),
        ("unknown_policy", "blank/NA remains NULL; zeros are preserved only when explicit in source"),
        ("competition_scope", "historical source observations other than preseason; original competition labels preserved"),
        ("source_lineage_policy", "NBA Stats, SportsDataverse, Eoin are overlapping NBA Stats-derived family"),
    ])

    # Bio catalog is keyed only by the source-native Basketball-Reference ID.
    career = db.execute("SELECT * FROM bref_player_career_info ORDER BY source_row").fetchall()
    db.executemany("""INSERT INTO candidate_player VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        [(r["player_id"],r["player"],r["pos"],number(r["ht_in_in"],True),number(r["wt"],True),
          r["birth_date"],r["colleges"],number(r["from"],True),number(r["to"],True),
          "bref_v56","bref_player_career_info",r["source_row"],r["source_file"],r["source_sha256"])
         for r in career if r["player_id"]])

    # Regular season totals stay as observations (including explicit TOT rows), not sums.
    source_rows = db.execute("SELECT * FROM bref_player_totals WHERE lg IN ('NBA','BAA') ORDER BY source_row")
    coverage: dict[tuple[str,str,int,str,str], list[int]] = defaultdict(lambda: [0,0])
    raw_fields = ["age","g","gs","mp","fg","fga","fg_percent","x3p","x3pa","x3p_percent",
                  "x2p","x2pa","x2p_percent","e_fg_percent","ft","fta","ft_percent","orb","drb",
                  "trb","ast","stl","blk","tov","pf","pts","trp_dbl"]
    int_fields = {"age","g","gs","mp","fg","fga","x3p","x3pa","x2p","x2pa","ft","fta",
                  "orb","drb","trb","ast","stl","blk","tov","pf","pts","trp_dbl"}
    stat_rows = []
    for r in source_rows:
        year = number(r["season"],True)
        if year is None: continue
        vals = {f:r[f] for f in raw_fields}
        stat_rows.append((year,r["lg"],r["player_id"],r["player"],r["team"],r["pos"],
          *[number(r[f], f in int_fields) for f in ["g","gs","mp","fg","fga","fg_percent","x3p","x3pa","x3p_percent","x2p","x2pa","x2p_percent","e_fg_percent","ft","fta","ft_percent","orb","drb","trb","ast","stl","blk","tov","pf","pts","trp_dbl"]],
          json.dumps(vals,ensure_ascii=False,sort_keys=True),"bref_v56","bref_player_totals",r["source_row"],
          r["source_file"],r["source_sha256"]))
    stat_sql=("INSERT INTO candidate_player_season_stats "
      "(season_end_year,league,bref_player_id,player_name,team_code,position,games,games_started,minutes,"
      "field_goals,field_goal_attempts,field_goal_pct,three_pointers,three_point_attempts,three_point_pct,"
      "two_pointers,two_point_attempts,two_point_pct,effective_fg_pct,free_throws,free_throw_attempts,"
      "free_throw_pct,offensive_rebounds,defensive_rebounds,rebounds,assists,steals,blocks,turnovers,"
      "personal_fouls,points,triple_doubles,raw_values_json,source_id,source_table,source_row,source_file,source_sha256) "
      "VALUES("+",".join("?" for _ in range(38))+")")
    db.executemany(stat_sql, stat_rows)

    # Coverage for every season-keyed Basketball-Reference-derived table/field.
    bref_table_fields={}
    for (table,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'bref_%' ORDER BY name"):
        cols=[r["name"] for r in db.execute(f"PRAGMA table_info(\"{table}\")")]
        fields=[f for f in cols if f not in {"source_row","source_file","source_sha256"}]
        if "season" not in fields:
            continue
        bref_table_fields[table]=fields
        quoted=",".join('"'+f.replace('"','""')+'"' for f in fields)
        for rec in db.execute(f'SELECT {quoted} FROM "{table}"'):
            year=number(rec["season"],True)
            if year is None: continue
            for field in fields:
                league=(str(rec["lg"]).upper() if "lg" in fields and rec["lg"] else "unspecified")
                key=("bref_v56",table,year,league,field); item=coverage[key]; item[0]+=1
                value=rec[field]
                if value is not None and str(value).strip() not in {"","NA","N/A","null","None","—","–"}:
                    item[1]+=1

    # Preserve known draft order only. Missing/NA rank fields remain NULL.
    for r in db.execute("SELECT * FROM bref_draft_pick_history WHERE lg IN ('NBA','BAA') ORDER BY season,source_row"):
        db.execute("""INSERT INTO candidate_draft_pick
        (season_end_year,league,overall_pick,round_number,round_pick,team_label,player_name,bref_player_id,
           college_or_affiliation,pick_number_basis,raw_values_json,source_id,source_table,source_row,source_file,source_sha256)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          (number(r["season"],True),r["lg"],number(r["overall_pick"],True),number(r["round"],True),None,
           r["tm"],r["player"],r["player_id"],r["college"],"source_reported_overall_pick_or_unknown",
           json.dumps({k:r[k] for k in ["season","lg","overall_pick","round","tm","player","player_id","college"]},ensure_ascii=False),
           "bref_v56","bref_draft_pick_history",r["source_row"],r["source_file"],r["source_sha256"]))
    for r in db.execute("SELECT * FROM nba_2026_draft_picks ORDER BY overall_pick"):
        db.execute("""INSERT INTO candidate_draft_pick
          (season_end_year,league,overall_pick,round_number,round_pick,team_label,player_name,bref_player_id,
           college_or_affiliation,pick_number_basis,raw_values_json,source_id,source_table,source_row,source_file,source_sha256)
          VALUES(2026,'NBA',?,?,?, ?,?,NULL,?,'official_article_overall; round derived from 30-pick rounds', ?, 'nba_2026_draft','nba_2026_draft_picks',?, 'nba-com-2026-draft-order.html',?)""",
          (r["overall_pick"],r["round_number"],r["round_pick"],r["drafting_team"],r["player_name"],r["affiliation"],
           json.dumps({k:r[k] for k in ["overall_pick","round_number","round_pick","drafting_team","player_name","affiliation","raw_line"]},ensure_ascii=False),
           r["overall_pick"],r["source_sha256"]))

    # Conservative source-ID crosswalk: exact normalized names and a shared season;
    # ambiguous name/season pairs are retained as ambiguous evidence, never auto-merged.
    bref_map: dict[tuple[int,str], set[str]] = defaultdict(set)
    nba_map: dict[tuple[int,str], set[str]] = defaultdict(set)
    for year,pid,name in db.execute("SELECT season,player_id,player FROM bref_player_totals WHERE lg='NBA' AND player_id IS NOT NULL"):
        norm=normalize_name(name)
        if norm and pid: bref_map[(int(year),norm)].add(str(pid))
    for year,pid,first,last in db.execute("SELECT season,person_id,first_name,family_name FROM nba_stats_player_boxscores WHERE person_id IS NOT NULL"):
        norm=normalize_name(f"{first or ''} {last or ''}")
        if norm: nba_map[(int(year),norm)].add(str(pid))
    xwalk=[]
    for key in sorted(bref_map.keys() & nba_map.keys()):
        b_ids,n_ids=bref_map[key],nba_map[key]
        status="unique_name_candidate" if len(b_ids)==len(n_ids)==1 else "ambiguous_name_candidate"
        for bid in sorted(b_ids):
            for nid in sorted(n_ids): xwalk.append((key[0],bid,nid,key[1],status))
    db.executemany("INSERT INTO candidate_player_identity_crosswalk VALUES(?,?,?,?,?)",xwalk)

    # NBA Stats-derived Parquet source rows: keep its competition type code verbatim.
    ns_fields=["team_id","team_city","team_name","team_tricode","team_slug","side","person_id","first_name","family_name","name_i","player_slug","position","comment","jersey_num","minutes","field_goals_made","field_goals_attempted","field_goals_percentage","three_pointers_made","three_pointers_attempted","three_pointers_percentage","free_throws_made","free_throws_attempted","free_throws_percentage","rebounds_offensive","rebounds_defensive","rebounds_total","assists","steals","blocks","turnovers","fouls_personal","points","plus_minus_points","game_id","season","season_type_id"]
    target_fields="source_id,source_row,season_end_year,game_id,game_date,source_competition_label,source_competition_subtype,player_id,player_name,team_id,team_name,minutes_raw,points,assists,rebounds,offensive_rebounds,defensive_rebounds,steals,blocks,turnovers,personal_fouls,field_goals_made,field_goals_attempted,three_pointers_made,three_pointers_attempted,free_throws_made,free_throws_attempted,plus_minus,raw_values_json,source_table,source_file,source_sha256"
    game_player_sql="INSERT INTO candidate_game_player_observation ("+target_fields+") VALUES ("+",".join("?" for _ in range(32))+")"
    game_batch=[]
    for r in db.execute("SELECT * FROM nba_stats_player_boxscores ORDER BY source_row"):
        raw={k:r[k] for k in ns_fields}
        vals=("sportsdataverse_nba",r["source_row"],r["season"],r["game_id"],None,None,str(r["season_type_id"]),str(r["person_id"] or ""),
          f"{r['first_name'] or ''} {r['family_name'] or ''}".strip(),str(r["team_id"] or ""),r["team_name"],r["minutes"],
          r["points"],r["assists"],r["rebounds_total"],r["rebounds_offensive"],r["rebounds_defensive"],r["steals"],r["blocks"],r["turnovers"],r["fouls_personal"],r["field_goals_made"],r["field_goals_attempted"],r["three_pointers_made"],r["three_pointers_attempted"],r["free_throws_made"],r["free_throws_attempted"],r["plus_minus_points"],json.dumps(raw,ensure_ascii=False),"nba_stats_player_boxscores",r["source_file"],r["source_sha256"])
        game_batch.append(vals)
        if len(game_batch)>=2000:
            db.executemany(game_player_sql,game_batch); game_batch.clear()
        for f in ns_fields:
            y=int(r["season"]); x=coverage[("sportsdataverse_nba","player_game_boxscores",y,"NBA",f)]; x[0]+=1
            if r[f] is not None and r[f] != "": x[1]+=1
    if game_batch: db.executemany(game_player_sql,game_batch)

    # Eoin observations are retained separately, with its original game labels.
    eoin_hash=db.execute("SELECT sha256 FROM source_assets WHERE artifact_path=?",(str(eoin_stats_file.relative_to(ROOT)),)).fetchone()[0]
    eoin_rows=0
    game_batch=[]
    with eoin_stats_file.open(encoding="utf-8",newline="") as f:
        reader=csv.DictReader(f)
        for row in reader:
            eoin_rows+=1
            date=row.get("gameDate") or row.get("gameDateTimeEst")
            y=season_from_date(date) or season_from_game_id(row.get("gameId"),row.get("gameType"))
            if re.sub(r"[^a-z]", "", (row.get("gameType") or "").lower()) == "preseason":
                excluded[("player_game_observations",y,row.get("gameType") or "Preseason",eoin_stats_file.name,eoin_hash)]+=1
                continue
            def num(k): return number(row.get(k))
            raw_fields_e=list(row)
            raw=json.dumps(row,ensure_ascii=False,separators=(",",":"))
            common=("eoin_v515",eoin_rows,y,row.get("gameId"),row.get("gameDate") or row.get("gameDateTimeEst"),row.get("gameType"),row.get("gameLabel"),
              row.get("personId"),f"{row.get('firstName','')} {row.get('lastName','')}".strip(),row.get("playerteamId"),row.get("playerteamName"),row.get("numMinutes"),
              num("points"),num("assists"),num("reboundsTotal"),num("reboundsOffensive"),num("reboundsDefensive"),num("steals"),num("blocks"),num("turnovers"),num("foulsPersonal"),num("fieldGoalsMade"),num("fieldGoalsAttempted"),num("threePointersMade"),num("threePointersAttempted"),num("freeThrowsMade"),num("freeThrowsAttempted"),num("plusMinusPoints"),raw,"eoinamoore-v515-PlayerStatistics.csv",eoin_stats_file.name,eoin_hash)
            game_batch.append(common)
            if len(game_batch)>=2000:
                db.executemany(game_player_sql,game_batch); game_batch.clear()
            if y:
                for field in raw_fields_e:
                    x=coverage[("eoin_v515","player_game_observations",y,"NBA",field)]; x[0]+=1
                    if row.get(field) not in (None,""): x[1]+=1
    if game_batch: db.executemany(game_player_sql,game_batch)
    # Eoin game catalog; full raw row is retained for fields not normalized above.
    eoin_games_hash=db.execute("SELECT sha256 FROM source_assets WHERE artifact_path=?",(str(eoin_games_file.relative_to(ROOT)),)).fetchone()[0]
    game_fields="source_id,source_row,season_end_year,game_id,game_date,source_competition_label,source_competition_subtype,home_team_id,away_team_id,home_score,away_score,raw_values_json,source_table,source_file,source_sha256"
    game_sql="INSERT INTO candidate_game_observation ("+game_fields+") VALUES ("+",".join("?" for _ in range(15))+")"
    game_batch=[]
    eoin_game_fields=[]
    with eoin_games_file.open(encoding="utf-8",newline="") as f:
        reader=csv.DictReader(f)
        for i,row in enumerate(reader,1):
            if not eoin_game_fields: eoin_game_fields=list(row)
            date=row.get("gameDate") or row.get("gameDateTimeEst")
            y=season_from_date(date) or season_from_game_id(row.get("gameId"),row.get("gameType"))
            if re.sub(r"[^a-z]", "", (row.get("gameType") or "").lower()) == "preseason":
                excluded[("game_observations",y,row.get("gameType") or "Preseason",eoin_games_file.name,eoin_games_hash)]+=1
                continue
            raw=json.dumps(row,ensure_ascii=False,separators=(",",":"))
            vals=("eoin_v515",i,y,row.get("gameId"),date,row.get("gameType"),row.get("gameLabel"),
              row.get("hometeamId"),row.get("awayteamId"),number(row.get("homeScore")),number(row.get("awayScore")),raw,
              "eoinamoore-v515-Games.csv",eoin_games_file.name,eoin_games_hash)
            game_batch.append(vals)
            if len(game_batch)>=2000:
                db.executemany(game_sql,game_batch); game_batch.clear()
            if y:
                for field,value in row.items():
                    item=coverage[("eoin_v515","game_observations",y,"NBA",field)]; item[0]+=1
                    if value not in (None,""): item[1]+=1
    if game_batch: db.executemany(game_sql,game_batch)
    db.executemany("INSERT INTO candidate_excluded_source_rows VALUES('eoin_v515',?,?,?,?,'historical preseason is out of scope',?,?)",
        [(dataset,year,label,count,filename,file_hash)
         for (dataset,year,label,filename,file_hash),count in excluded.items()])

    # Explicitly record source gaps for every season in the declared window.
    with eoin_stats_file.open(encoding="utf-8",newline="") as f:
        eoin_player_fields=csv.DictReader(f).fieldnames or []
    for year in range(1947,2027):
        for field in ns_fields:
            coverage.setdefault(("sportsdataverse_nba","player_game_boxscores",year,"NBA",field),[0,0])
        for dataset,fields in (("player_game_observations",eoin_player_fields),("game_observations",eoin_game_fields)):
            for field in fields:
                coverage.setdefault(("eoin_v515",dataset,year,"NBA",field),[0,0])
    for table,fields in bref_table_fields.items():
        cols={r["name"] for r in db.execute(f"PRAGMA table_info(\"{table}\")")}
        if "lg" in cols:
            leagues=[str(r[0]).upper() for r in db.execute(f'SELECT DISTINCT lg FROM "{table}" WHERE lg IS NOT NULL ORDER BY lg')]
        else:
            leagues=["unspecified"]
        for league in leagues:
            for year in range(1947,2027):
                for field in fields:
                    coverage.setdefault(("bref_v56",table,year,league,field),[0,0])
    # Statuses mean source presence only; historical applicability is a separate review.
    for (sid,dataset,year,league,field),(rows,nonnull) in coverage.items():
        status=("no_source_records" if rows==0 else "no_values_in_source" if nonnull==0 else
                "present_in_all_rows" if nonnull==rows else "partially_present")
        db.execute("INSERT INTO candidate_field_season_coverage VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (sid,dataset,year,league,field,rows,nonnull,rows-nonnull,status,
                    field_applicability(field, league, year, rows, nonnull, dataset)))

    db.executescript("""
      CREATE INDEX ix_candidate_season_player ON candidate_player_season_stats(season_end_year,league,bref_player_id);
      CREATE INDEX ix_candidate_draft_year ON candidate_draft_pick(season_end_year,league,overall_pick);
      CREATE INDEX ix_candidate_game_player ON candidate_game_player_observation(season_end_year,player_id,game_id);
      CREATE INDEX ix_candidate_game_id ON candidate_game_observation(game_id);
      CREATE INDEX ix_candidate_coverage ON candidate_field_season_coverage(dataset,season_end_year,source_league,field_name);
    """)
    bref_source_count=db.execute("SELECT count(*) FROM bref_player_totals WHERE lg IN ('NBA','BAA')").fetchone()[0]
    bref_draft_source_count=db.execute("SELECT count(*) FROM bref_draft_pick_history WHERE lg IN ('NBA','BAA')").fetchone()[0]
    source_boxscore_count=db.execute("SELECT count(*) FROM nba_stats_player_boxscores").fetchone()[0]
    checks={
      "sqlite_integrity": db.execute("PRAGMA integrity_check").fetchone()[0],
      "source_db_hash_matches_manifest": (db.execute("SELECT value FROM candidate_meta WHERE key='source_layer_sha256'").fetchone()[0]==source_hash),
      "season_rows_missing_provenance": db.execute("SELECT count(*) FROM candidate_player_season_stats WHERE source_sha256 IS NULL OR source_file IS NULL").fetchone()[0],
      "draft_rows_missing_provenance": db.execute("SELECT count(*) FROM candidate_draft_pick WHERE source_sha256 IS NULL OR source_file IS NULL").fetchone()[0],
      "eoin_player_game_rows_imported": db.execute("SELECT count(*) FROM candidate_game_player_observation WHERE source_id='eoin_v515'").fetchone()[0],
      "nba_stats_player_game_rows_imported": db.execute("SELECT count(*) FROM candidate_game_player_observation WHERE source_id='sportsdataverse_nba'").fetchone()[0],
      "official_2026_draft_picks": db.execute("SELECT count(*) FROM candidate_draft_pick WHERE season_end_year=2026 AND source_id='nba_2026_draft'").fetchone()[0],
      "preseason_player_rows_excluded": sum(count for (dataset,_,_,_,_),count in excluded.items() if dataset=="player_game_observations"),
      "preseason_game_rows_excluded": sum(count for (dataset,_,_,_,_),count in excluded.items() if dataset=="game_observations"),
      "preseason_season_appearance_rows_excluded": sum(count for (dataset,_,_,_,_),count in excluded.items() if dataset=="season_appearances"),
      "season_source_rows_match": db.execute("SELECT count(*) FROM candidate_player_season_stats").fetchone()[0]==bref_source_count,
      "bref_draft_source_rows_match": db.execute("SELECT count(*) FROM candidate_draft_pick WHERE source_id='bref_v56'").fetchone()[0]==bref_draft_source_count,
      "nba_stats_source_rows_match": db.execute("SELECT count(*) FROM candidate_game_player_observation WHERE source_id='sportsdataverse_nba'").fetchone()[0]==source_boxscore_count,
      "unmatched_asset_hash_rows": db.execute("""SELECT count(*) FROM candidate_player_season_stats s
        WHERE NOT EXISTS (SELECT 1 FROM source_assets a WHERE a.source_id=s.source_id AND a.sha256=s.source_sha256)""").fetchone()[0]
        +db.execute("""SELECT count(*) FROM candidate_player p
        WHERE NOT EXISTS (SELECT 1 FROM source_assets a WHERE a.source_id=p.source_id AND a.sha256=p.source_sha256)""").fetchone()[0]
        +db.execute("""SELECT count(*) FROM candidate_draft_pick d
        WHERE NOT EXISTS (SELECT 1 FROM source_assets a WHERE a.source_id=d.source_id AND a.sha256=d.source_sha256)""").fetchone()[0]
        +db.execute("""SELECT count(*) FROM candidate_game_player_observation g
        WHERE NOT EXISTS (SELECT 1 FROM source_assets a WHERE a.source_id=g.source_id AND a.sha256=g.source_sha256)""").fetchone()[0]
        +db.execute("""SELECT count(*) FROM candidate_game_observation g
        WHERE NOT EXISTS (SELECT 1 FROM source_assets a WHERE a.source_id=g.source_id AND a.sha256=g.source_sha256)""").fetchone()[0],
      "unmatched_exclusion_hash_rows": db.execute("""SELECT count(*) FROM source_exclusions x
        WHERE NOT EXISTS (SELECT 1 FROM source_assets a WHERE a.source_id=x.source_id AND a.sha256=x.source_sha256)""").fetchone()[0],
      "eoin_game_rows_missing_season": db.execute("SELECT count(*) FROM candidate_game_player_observation WHERE source_id='eoin_v515' AND season_end_year IS NULL").fetchone()[0],
      "field_applicability_unassessed_rows": db.execute("SELECT count(*) FROM candidate_field_season_coverage WHERE applicability_status='not_assessed'").fetchone()[0],
      "preseason_records_in_candidate": db.execute("""SELECT
        (SELECT count(*) FROM candidate_game_player_observation WHERE source_id='eoin_v515' AND replace(lower(source_competition_label),' ','')='preseason')
        +(SELECT count(*) FROM candidate_game_observation WHERE source_id='eoin_v515' AND replace(lower(source_competition_label),' ','')='preseason')
        +(SELECT count(*) FROM sqlite_master WHERE type='table' AND name='eoin_season_appearances')""").fetchone()[0],
    }
    required={"sqlite_integrity":"ok","source_db_hash_matches_manifest":True,
      "season_rows_missing_provenance":0,"draft_rows_missing_provenance":0,
      "season_source_rows_match":True,"bref_draft_source_rows_match":True,
      "nba_stats_source_rows_match":True,"unmatched_asset_hash_rows":0,
      "unmatched_exclusion_hash_rows":0,
      "eoin_game_rows_missing_season":0,"field_applicability_unassessed_rows":0,
      "preseason_records_in_candidate":0}
    failures={k:(checks.get(k),expected) for k,expected in required.items() if checks.get(k)!=expected}
    if failures: raise RuntimeError(f"candidate validation failed: {failures}")
    for k,v in checks.items():
        db.execute("INSERT INTO candidate_build_checks VALUES(?,?,?)",(k,str(v),json.dumps({"expected":"ok" if k=="sqlite_integrity" else None})))
    db.commit()
    integrity=checks["sqlite_integrity"]
    if integrity!="ok": raise RuntimeError(f"integrity_check failed: {integrity}")
    result={"candidate":str(output),"candidate_sha256":sha256(output),"bytes":output.stat().st_size,
      "source_layer_sha256":source_hash,"integrity_check":integrity,
      "players":db.execute("SELECT count(*) FROM candidate_player").fetchone()[0],
      "player_season_observations":db.execute("SELECT count(*) FROM candidate_player_season_stats").fetchone()[0],
      "nba_draft_observations":db.execute("SELECT count(*) FROM candidate_draft_pick WHERE league='NBA'").fetchone()[0],
      "nba_and_baa_draft_observations":db.execute("SELECT count(*) FROM candidate_draft_pick").fetchone()[0],
      "unique_name_crosswalk_rows":db.execute("SELECT count(*) FROM candidate_player_identity_crosswalk WHERE match_status='unique_name_candidate'").fetchone()[0],
      "ambiguous_name_crosswalk_rows":db.execute("SELECT count(*) FROM candidate_player_identity_crosswalk WHERE match_status='ambiguous_name_candidate'").fetchone()[0],
      "game_player_observations":[dict(zip(("source_id","rows"),tuple(row))) for row in db.execute("SELECT source_id,count(*) FROM candidate_game_player_observation GROUP BY source_id")],
      "games":db.execute("SELECT count(*) FROM candidate_game_observation").fetchone()[0],
      "coverage_rows":db.execute("SELECT count(*) FROM candidate_field_season_coverage").fetchone()[0],
      "excluded_source_rows":[dict(zip(("dataset","season_end_year","competition_label","rows"),tuple(row))) for row in db.execute("SELECT dataset,season_end_year,source_competition_label,excluded_row_count FROM candidate_excluded_source_rows ORDER BY dataset,season_end_year,source_competition_label")],
      "season_stats_years":tuple(db.execute("SELECT min(season_end_year),max(season_end_year),count(distinct season_end_year) FROM candidate_player_season_stats WHERE league='NBA'").fetchone()),
      "draft_years":tuple(db.execute("SELECT min(season_end_year),max(season_end_year),count(distinct season_end_year) FROM candidate_draft_pick WHERE league='NBA'").fetchone())}
    db.close()
    manifest={"build_status":"isolated_application_candidate_not_connected_to_bot","build_script":"scripts/build_nba_app_candidate.py",
      "candidate":str(output.relative_to(ROOT)),"candidate_sha256":result["candidate_sha256"],"source_layer_sha256":source_hash,
      "checks":checks,
      "counts":{k:v for k,v in result.items() if k not in {"candidate","candidate_sha256","source_layer_sha256","bytes","integrity_check"}},
      "limits":["Field applicability has not been adjudicated by era; nulls are retained as unknown or absent in source.",
        "NBA/Basketball-Reference season totals are observations, and TOT rows are not summed with club rows.",
        "NBA Stats parquet and Eoin rows overlap upstream; source observations are kept separate.",
        "Player crosswalk is exact normalized name + season evidence, not an authoritative identity merge.",
        "NBA Stats boxscore archive begins 1996-97; pre-1996 game-level coverage depends on Eoin archive and is not independently verified.",
        "2026 NBA draft round/pick within round are derived from 30-pick rounds; the official article directly supplies the overall sequence."]}
    manifest_path=output.with_suffix(".json")
    manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2,default=str)+"\n",encoding="utf-8")
    result["manifest"]=str(manifest_path)
    return result


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=OUTPUT)
    args=parser.parse_args()
    print(json.dumps(build(args.output.resolve()),ensure_ascii=False,indent=2,default=str))


if __name__=="__main__": main()
