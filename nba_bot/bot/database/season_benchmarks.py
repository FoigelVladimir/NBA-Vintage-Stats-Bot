"""Offline season benchmarks: components, participation weights and source positions."""

import math
import re
import sqlite3
from _thread import LockType
from collections import defaultdict
from collections.abc import Hashable
from functools import lru_cache
from threading import Lock
from typing import Any
from weakref import WeakValueDictionary

POSITIONS = {"PG", "SG", "SF", "PF", "C"}
ADVANCED = {
    "PER": "per",
    "ORB%": "orb_percent",
    "DRB%": "drb_percent",
    "TRB%": "trb_percent",
    "AST%": "ast_percent",
    "STL%": "stl_percent",
    "BLK%": "blk_percent",
    "TOV%": "tov_percent",
    "OWS": "ows",
    "DWS": "dws",
    "WS": "ws",
    "WS/48": "ws_48",
    "OBPM": "obpm",
    "DBPM": "dbpm",
    "BPM": "bpm",
    "VORP": "vorp",
    "USG%": "usg_percent",
}


def numeric(value: object) -> float | None:
    try:
        result = float(str(value))
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def _unique(rows: list[sqlite3.Row]) -> dict[str, Any]:
    from bot.database.archive_read_repository import _aggregate

    grouped: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for r in rows:
        grouped[r["bref_player_id"]].append(r)
    return {key: _aggregate(values)[0] for key, values in grouped.items() if key}


_season_gate = Lock()
_season_locks: WeakValueDictionary[tuple[str, Hashable, int], LockType] = WeakValueDictionary()


def _season(
    path: str, mtime: Hashable, year: int
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    # lru_cache alone allows multiple threads to compute the same cold entry.
    # Keep one calculation per key without serializing unrelated seasons; weak
    # references release idle locks, while the result cache remains bounded.
    key = (path, mtime, year)
    with _season_gate:
        lock = _season_locks.get(key)
        if lock is None:
            lock = Lock()
            _season_locks[key] = lock
    with lock:
        return _season_cached(path, mtime, year)


@lru_cache(maxsize=160)
def _season_cached(
    path: str, mtime: Hashable, year: int
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    db = sqlite3.connect(path + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        # A cohort must use one snapshot across its input tables while imports
        # can commit concurrently. WAL readers do not block the writer.
        db.execute("BEGIN")
        rows = _unique(
            db.execute(
                "SELECT * FROM candidate_player_season_stats WHERE season_end_year=? AND league IN ('NBA','BAA')",
                (year,),
            ).fetchall()
        )
        # Ambiguous/hybrid source roles stay unclassified unless PBP supplies an explicit majority.
        rows = {k: r for k, r in rows.items() if r is not None}
        # A complete list of imported stat rows is not proof of a complete cohort.
        # Compare identities with the separate source-season catalogue first.
        catalogue_exists = bool(db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='bref_player_season_info'"
        ).fetchone())
        expected = {
            r[0] for r in db.execute(
                "SELECT DISTINCT player_id FROM bref_player_season_info "
                "WHERE season=? AND lg IN ('NBA','BAA')", (str(year),)
            )
        } if catalogue_exists else set()
        complete_cohort = bool(expected) and expected == set(rows)
        roles = {
            key: r["position"] if r["position"] in POSITIONS else None
            for key, r in rows.items()
        }
        advanced: dict[str, list[sqlite3.Row]] = defaultdict(list)
        pbp: dict[str, list[sqlite3.Row]] = defaultdict(list)
        for table, target in [
            ("bref_advanced", advanced),
            ("bref_player_play_by_play", pbp),
        ]:
            if db.execute(
                "SELECT 1 FROM sqlite_master WHERE name=?", (table,)
            ).fetchone():
                for r in db.execute(
                    f"SELECT * FROM {table} WHERE season=? AND lg IN ('NBA','BAA')",
                    (str(year),),
                ):
                    target[r["player_id"]].append(r)

        def selected(records: list[sqlite3.Row]) -> Any:
            totals = [r for r in records if re.fullmatch(r"\d+TM|TOT", r["team"] or "")]
            result = totals or records
            return result[0] if len(result) == 1 else None

        for key, records in pbp.items():
            r = selected(records)
            if r is not None and not roles.get(key):
                weights = {p: numeric(r[p.lower() + "_percent"]) for p in POSITIONS}
                valid = {p: v for p, v in weights.items() if v is not None}
                if valid:
                    best = max(valid, key=lambda key: valid[key])
                    if (
                        valid[best] > sum(valid.values()) * 0.5
                        and sum(v == valid[best] for v in valid.values()) == 1
                    ):
                        roles[key] = best
        result = {}
        for group in ["league", *sorted(POSITIONS)]:
            population = {
                k: r
                for k, r in rows.items()
                if r["games"] and (group == "league" or roles.get(k) == group)
            }
            values = {}

            def total(field: str) -> Any:
                nums = [numeric(r[field]) for r in population.values()]
                return sum(nums) if nums and all(v is not None for v in nums) else None

            gp = total("games")
            for label, field in {
                "PTS": "points",
                "REB": "rebounds",
                "AST": "assists",
                "STL": "steals",
                "BLK": "blocks",
                "TOV": "turnovers",
                "MIN": "minutes",
                "OREB": "offensive_rebounds",
                "DREB": "defensive_rebounds",
                "PF": "personal_fouls",
                "FGM": "field_goals",
                "FGA": "field_goal_attempts",
                "3PM": "three_pointers",
                "3PA": "three_point_attempts",
                "FTM": "free_throws",
                "FTA": "free_throw_attempts",
            }.items():
                n = total(field)
                values[label] = n / gp if n is not None and gp else None
            values["GP"] = (
                gp / len(population) if population and gp is not None else None
            )
            fg, fga, threes, threepa, ft, fta, pts, ast, tov = [
                total(f)
                for f in (
                    "field_goals",
                    "field_goal_attempts",
                    "three_pointers",
                    "three_point_attempts",
                    "free_throws",
                    "free_throw_attempts",
                    "points",
                    "assists",
                    "turnovers",
                )
            ]

            def ratio(n: Any, d: Any) -> Any:
                return n / d if n is not None and d else None

            values.update(
                {
                    "FG%": ratio(fg, fga),
                    "3PT%": ratio(threes, threepa),
                    "FT%": ratio(ft, fta),
                    "TS%": ratio(pts, 2 * (fga + 0.44 * fta))
                    if fga is not None and fta is not None
                    else None,
                    "eFG%": ratio(fg + 0.5 * threes, fga)
                    if fg is not None and threes is not None
                    else None,
                    "3PAr": ratio(threepa, fga),
                    "FTr": ratio(fta, fga),
                    "AST/TOV": ratio(ast, tov),
                }
            )
            stl, blk = total("steals"), total("blocks")
            values["Stocks"] = (
                (stl + blk) / gp if stl is not None and blk is not None and gp else None
            )
            # Hollinger Game Score is linear in confirmed box-score components.
            coefficients = {
                "points": 1,
                "field_goals": 0.4,
                "field_goal_attempts": -0.7,
                "free_throw_attempts": -0.4,
                "free_throws": 0.4,
                "offensive_rebounds": 0.7,
                "defensive_rebounds": 0.3,
                "steals": 1,
                "assists": 0.7,
                "blocks": 0.7,
                "personal_fouls": -0.4,
                "turnovers": -1,
            }
            components = [total(f) for f in coefficients]
            values["GmSc"] = (
                sum(v * w for v, w in zip(components, coefficients.values())) / gp
                if gp and all(v is not None for v in components)
                else None
            )
            for label, column in ADVANCED.items():
                observations = []
                for key in population:
                    r = selected(advanced[key])
                    v = numeric(r[column]) if r else None
                    weight = (
                        1
                        if label in {"OWS", "DWS", "WS", "VORP"}
                        else numeric(r["mp"])
                        if r
                        else None
                    )
                    if v is not None and weight is not None and weight > 0:
                        observations.append((v, weight))
                values[label] = (
                    sum(v * w for v, w in observations)
                    / sum(w for _, w in observations)
                    if observations
                    else None
                )
            for label, column in [
                ("On-Court Net Rating", "on_court_plus_minus_per_100_poss"),
                ("On/Off Differential", "net_plus_minus_per_100_poss"),
            ]:
                obs = []
                for key in population:
                    r = selected(pbp[key])
                    v = numeric(r[column]) if r else None
                    mp = numeric(r["mp"]) if r else None
                    if v is not None and mp and mp > 0:
                        obs.append((v, mp))
                values[label] = (
                    sum(v * w for v, w in obs) / sum(w for _, w in obs) if obs else None
                )
            # Derive off-court per player before averaging: missing fields must
            # not subtract two averages of different populations.
            off_observations = []
            for key in population:
                r = selected(pbp[key])
                on = numeric(r["on_court_plus_minus_per_100_poss"]) if r else None
                differential = numeric(r["net_plus_minus_per_100_poss"]) if r else None
                mp = numeric(r["mp"]) if r else None
                if on is not None and differential is not None and mp and mp > 0:
                    off_observations.append((on - differential, mp))
            values["Off-Court Net Rating"] = (
                sum(v * w for v, w in off_observations)
                / sum(w for _, w in off_observations)
                if off_observations
                else None
            )
            from bot.analytics.rules.era_registry import EraRegistry
            from bot.analytics.rules.qualifier_rules import QualificationPolicy
            from bot.domain.metric_bands import derived_observation, quartiles

            scheduled = EraRegistry.get_rule_spec(
                f"{year - 1}-{year % 100:02d}"
            ).total_scheduled_games
            qualified = {
                k: r
                for k, r in population.items()
                if QualificationPolicy.qualifies_for_cohort(
                    int(r["games"]),
                    scheduled,
                    (numeric(r["minutes"]) or 0) / r["games"],
                )
            }
            for code in tuple(values) if complete_cohort else ():
                band_observations: list[float | None] = []
                for key, row in qualified.items():
                    gp_player = numeric(row["games"])
                    fields = {
                        "PTS": "points",
                        "REB": "rebounds",
                        "AST": "assists",
                        "STL": "steals",
                        "BLK": "blocks",
                        "TOV": "turnovers",
                        "MIN": "minutes",
                        "OREB": "offensive_rebounds",
                        "DREB": "defensive_rebounds",
                        "PF": "personal_fouls",
                        "FGM": "field_goals",
                        "FGA": "field_goal_attempts",
                        "3PM": "three_pointers",
                        "3PA": "three_point_attempts",
                        "FTM": "free_throws",
                        "FTA": "free_throw_attempts",
                    }
                    v = None
                    if code in fields:
                        n = numeric(row[fields[code]])
                        v = n / gp_player if n is not None and gp_player else None
                    elif code == "GP":
                        v = gp_player
                    elif code in {"FG%", "3PT%", "FT%"}:
                        made, attempts = {
                            "FG%": ("field_goals", "field_goal_attempts"),
                            "3PT%": ("three_pointers", "three_point_attempts"),
                            "FT%": ("free_throws", "free_throw_attempts"),
                        }[code]
                        n, d = numeric(row[made]), numeric(row[attempts])
                        # An absent opportunity is not a low shooting percentage.
                        if d == 0:
                            continue
                        v = n / d if n is not None and d else None
                    elif code in ADVANCED:
                        record = selected(advanced[key])
                        v = numeric(record[ADVANCED[code]]) if record else None
                    elif code in {
                        "TS%",
                        "eFG%",
                        "3PAr",
                        "FTr",
                        "AST/TOV",
                        "Stocks",
                        "GmSc",
                    }:
                        v = derived_observation(
                            code, {k: numeric(row[k]) for k in row.keys()}
                        )
                    band_observations.append(v)
                bounds = quartiles(band_observations)
                if bounds:
                    values[code + "__q25"], values[code + "__q75"] = bounds
            result[group] = values
        return roles, result
    finally:
        db.close()


def get_season_context(player_id: int, season: str) -> dict[str, Any]:
    from bot.database.archive_read_repository import (
        _bref_player_id,
        _connect,
        _database_path,
        _season_end_year,
    )

    path = _database_path()
    year = _season_end_year(season)
    if path is None or not path.exists() or not year:
        return {}
    db = _connect(path, pooled=True)
    if db is None:
        return {}
    try:
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='candidate_player_season_stats'"
        ).fetchone():
            return {}
        bref = _bref_player_id(db, player_id)
        from bot.database.season_benchmark_generations import benchmark_revision
        revision = benchmark_revision(db, year)
    finally:
        db.close()
    roles, groups = _season(path.resolve().as_uri(), revision, year)
    pos = roles.get(bref or "")
    return {
        "season_position": pos,
        "benchmarks": {
            k: {
                "league": v,
                "position": groups.get(pos or "", {}).get(k),
                "q25": groups["league"].get(k + "__q25"),
                "q75": groups["league"].get(k + "__q75"),
            }
            for k, v in groups["league"].items()
            if "__q" not in k
        },
    }
