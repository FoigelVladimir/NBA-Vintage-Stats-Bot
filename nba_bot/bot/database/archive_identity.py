"""Resolve name candidates only through independent, unique counting fingerprints.

Original rows and their source hashes remain the evidence. This reads immutable
archive inputs once per database, without relabelling candidates as verified.
"""
import hashlib
import sqlite3
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy.pool import PoolProxiedConnection
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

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


def linked_by_fingerprint(db: "sqlite3.Connection | PoolProxiedConnection", bref: str, nba_id: int) -> bool:
    database = db.execute("PRAGMA database_list").fetchone()[2]
    return bool(database) and (bref, int(nba_id)) in fingerprint_links(database)


@lru_cache(maxsize=4)
def unverified_source_ids(database: str) -> dict[int, int]:
    """Keep unresolved B-Ref subjects separate from the proposed official NBA ID."""
    links = fingerprint_links(database)
    with sqlite3.connect(Path(database).as_uri() + "?mode=ro", uri=True) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='archive_player_id_crosswalk'").fetchone():
            return {}
        candidates: dict[int, set[str]] = defaultdict(set)
        confirmed: set[int] = set()
        for bref, nba, status in db.execute(
            "SELECT bref_player_id,nba_person_id,mapping_status FROM archive_player_id_crosswalk WHERE nba_person_id IS NOT NULL"):
            nba_id = int(nba)
            if status == "verified_biography_match" or (status == "unique_name_candidate" and (bref, nba_id) in links):
                confirmed.add(nba_id)
            elif status == "unique_name_candidate":
                candidates[nba_id].add(bref)
        # A legacy name candidate must not displace a proved NBA subject, or
        # choose one of several archive subjects sharing the proposed ID.
        return {nba: internal_id(next(iter(subjects))) for nba, subjects in candidates.items()
                if nba not in confirmed and len(subjects) == 1}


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


def resolve_archive_player_id(db: sqlite3.Connection, bref: str) -> int:
    """A source identity is sufficient; a proposed positive NBA identity is not."""
    if not db.execute("SELECT 1 FROM candidate_player WHERE bref_player_id=?", (bref,)).fetchone():
        raise ValueError("selection has no source player: " + bref)
    candidates = db.execute(
        "SELECT nba_person_id,mapping_status FROM archive_player_id_crosswalk "
        "WHERE bref_player_id=? AND nba_person_id IS NOT NULL", (bref,)
    ).fetchall()
    proven = {int(r[0]) for r in candidates if r[1] == "verified_biography_match" or
              (r[1] == "unique_name_candidate" and linked_by_fingerprint(db, bref, int(r[0])))}
    if len(proven) > 1:
        raise ValueError("conflicting verified identities: " + bref)
    if proven:
        nba_id = next(iter(proven))
        subjects = db.execute("SELECT bref_player_id,mapping_status FROM archive_player_id_crosswalk WHERE nba_person_id=?", (nba_id,)).fetchall()
        confirmed_subjects = {r[0] for r in subjects if r[1] == "verified_biography_match" or
                              (r[1] == "unique_name_candidate" and linked_by_fingerprint(db, r[0], nba_id))}
        if len(confirmed_subjects) != 1:
            raise ValueError("conflicting confirmed archive subjects: " + str(nba_id))
        return nba_id
    has_identities = db.execute("SELECT 1 FROM sqlite_master WHERE name='archive_player_identity'").fetchone()
    stored = db.execute("SELECT internal_id FROM archive_player_identity WHERE bref_player_id=?", (bref,)).fetchall() if has_identities else []
    identities = {int(r[0]) for r in stored}
    if len(identities) > 1:
        raise ValueError("conflicting source identities: " + bref)
    pid = next(iter(identities)) if identities else internal_id(bref)
    collisions = db.execute("SELECT bref_player_id FROM archive_player_identity WHERE internal_id=?", (pid,)).fetchall() if has_identities else []
    if pid >= 0 or any(r[0] != bref for r in collisions):
        raise ValueError("source identity collision")
    return pid
