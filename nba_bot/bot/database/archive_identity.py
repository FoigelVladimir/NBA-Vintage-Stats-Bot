"""Resolve name candidates only through independent, unique counting fingerprints.

Original rows and their source hashes remain the evidence. This reads immutable
archive inputs once per database, without relabelling candidates as verified.
"""
from collections import defaultdict
from functools import lru_cache
import hashlib
from pathlib import Path
import sqlite3


FIELDS = ("games", "points", "field_goals", "field_goal_attempts", "three_pointers",
          "three_point_attempts", "free_throws", "free_throw_attempts", "rebounds", "assists")
NBA_FIELDS = ("points", "field_goals_made", "field_goals_attempted", "three_pointers_made",
              "three_pointers_attempted", "free_throws_made", "free_throws_attempted", "rebounds_total", "assists")


def internal_id(bref: str) -> int:
    return -int.from_bytes(hashlib.sha256(bref.encode()).digest()[:6], "big")


@lru_cache(maxsize=4)
def fingerprint_links(database: str) -> frozenset[tuple[str, int]]:
    with sqlite3.connect(Path(database).as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"nba_stats_player_boxscores", "candidate_player_season_stats", "archive_player_id_crosswalk"}.issubset(tables):
            return frozenset()
        seasons = defaultdict(list)
        for row in db.execute("SELECT * FROM candidate_player_season_stats WHERE league='NBA'"):
            seasons[(row["bref_player_id"], row["season_end_year"])].append(row)
        signatures = defaultdict(set)
        early_signatures = defaultdict(set)
        for (bref, year), rows in seasons.items():
            total = [row for row in rows if row["team_code"] == "TOT" or (row["team_code"] or "").endswith("TM")]
            if len(total) == 1:
                row = total[0]
            elif len(rows) == 1:
                row = rows[0]
            else:
                continue
            early = tuple(row[field] for field in ("games", "points", "field_goals", "rebounds"))
            if year < 1997 and all(value is not None for value in early) and early[0] >= 20 and early[1] >= 100:
                early_signatures[(year, early)].add(bref)
            signature = tuple(row[field] for field in FIELDS)
            if any(value is None for value in signature):
                continue
            if row["games"] >= 20 and row["points"] >= 100 and row["field_goal_attempts"] >= 100:
                signatures[(year, signature)].add(bref)
        candidates = {(row[0], int(row[1])) for row in db.execute(
            "SELECT bref_player_id,nba_person_id FROM archive_player_id_crosswalk WHERE mapping_status='unique_name_candidate' AND nba_person_id IS NOT NULL")}
        sums = ",".join("sum(" + field + ")" for field in NBA_FIELDS)
        complete = " AND ".join("count(" + field + ")=count(*)" for field in NBA_FIELDS)
        query = ("SELECT person_id,season,count(DISTINCT game_id)," + sums +
            " FROM nba_stats_player_boxscores WHERE season_type_id='2' AND game_id LIKE '002%' "
            "AND minutes IS NOT NULL AND trim(minutes) NOT IN ('','0:00','00:00','0:00:00','DNP') "
            "GROUP BY person_id,season HAVING count(*)=count(DISTINCT game_id) AND " + complete)
        links = set()
        for row in db.execute(query):
            matching = signatures.get((row[1], tuple(row[2:])), set())
            if len(matching) == 1:
                link = (next(iter(matching)), row[0])
                if link in candidates:
                    links.add(link)
        if "candidate_game_player_observation" in tables:
            # Early Eoin FGA/AST differ from canonical archive totals. They are
            # not evidence of equality and never replace the canonical values.
            # Require two different seasons of unique GP/PTS/FGM/REB agreement.
            early_matches = defaultdict(set)
            rows = db.execute("""SELECT player_id,season_end_year,count(*),sum(points),sum(field_goals_made),sum(rebounds)
                FROM candidate_game_player_observation WHERE source_id='eoin_v515' AND season_end_year<1997
                AND substr('0000000000'||game_id,-10) LIKE '002%'
                AND (points>0 OR field_goals_made>0 OR rebounds>0 OR cast(minutes_raw AS REAL)>0)
                GROUP BY player_id,season_end_year HAVING count(*)=count(DISTINCT game_id)
                AND count(points)=count(*) AND count(field_goals_made)=count(*) AND count(rebounds)=count(*)""")
            for row in rows:
                matching = early_signatures.get((row[1], tuple(row[2:])), set())
                if len(matching) == 1 and row[0] is not None and str(row[0]).isdigit():
                    link = (next(iter(matching)), int(row[0]))
                    if link in candidates:
                        early_matches[link].add(row[1])
            links.update(link for link, years in early_matches.items() if len(years) >= 2)
        return frozenset(links)


def linked_by_fingerprint(db: sqlite3.Connection, bref: str, nba_id: int) -> bool:
    database = db.execute("PRAGMA database_list").fetchone()[2]
    return bool(database) and (bref, int(nba_id)) in fingerprint_links(database)


@lru_cache(maxsize=4)
def unverified_source_ids(database: str) -> dict[int, int]:
    """Keep unresolved B-Ref subjects separate from the proposed official NBA ID."""
    links = fingerprint_links(database)
    with sqlite3.connect(Path(database).as_uri() + "?mode=ro", uri=True) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='archive_player_id_crosswalk'").fetchone():
            return {}
        return {int(nba): internal_id(bref) for bref, nba in db.execute(
            "SELECT bref_player_id,nba_person_id FROM archive_player_id_crosswalk WHERE mapping_status='unique_name_candidate' AND nba_person_id IS NOT NULL")
            if (bref, int(nba)) not in links}


@lru_cache(maxsize=4)
def source_identities(database: str) -> dict[int, str]:
    with sqlite3.connect(Path(database).as_uri() + "?mode=ro", uri=True) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "candidate_player" not in tables:
            return {}
        identities = {}
        for bref, in db.execute("SELECT bref_player_id FROM candidate_player"):
            pid = internal_id(bref)
            if pid in identities and identities[pid] != bref:
                raise ValueError("source identity collision")
            identities[pid] = bref
        return identities
