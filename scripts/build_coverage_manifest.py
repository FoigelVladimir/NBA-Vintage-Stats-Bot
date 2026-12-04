"""Inventory locally stored seasons. The legacy compressed snapshot is optional."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile


ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "nba_bot" / "nba_bot.db"
COMPRESSED = ROOT / "nba_bot" / "data" / "nba.sqlite.gz"
NBADB = ROOT / "nba_bot" / "data" / "staging" / "nbadb-v238.sqlite"
OUTPUT = ROOT / "docs" / "coverage_manifest.json"
NBADB_SHA256 = "65b6412234d2d8817678d04f7cd2548aec82fec02b6c5b86679cade7572c21c7"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def counts_by_season(db: sqlite3.Connection, table: str, column: str) -> dict[str, int]:
    return {
        str(season): int(count)
        for season, count in db.execute(
            f"SELECT {column}, count(*) FROM {table} WHERE {column} IS NOT NULL GROUP BY {column}"
        )
    }


def main() -> None:
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        sources = {
            "season_archives": counts_by_season(db, "season_archives", "season_id"),
            "historical_standings": counts_by_season(db, "historical_standings", "season"),
            "historical_playoffs_series": counts_by_season(db, "historical_playoffs_series", "season"),
            "historical_champion_rosters": counts_by_season(db, "historical_champion_rosters", "season"),
            "team_ratings": counts_by_season(db, "team_ratings", "season"),
        }
        career = db.execute(
            "SELECT count(*),sum(gp_career>0),sum(gp_career>0 AND fg_pct IS NOT NULL AND ft_pct IS NOT NULL),"
            "sum(json_extract(career_payload,'$.source_version')=56), "
            "sum(json_extract(career_payload,'$.source_url') LIKE 'https://www.nba.com/stats/%') "
            "FROM players"
        ).fetchone()
        season_tables = [name for name in tables if name in {"team_season_appearances", "team_roster_snapshots"}]
        appearances_by_season: dict[str, dict[str, dict[str, int]]] = defaultdict(dict)
        if "team_season_appearances" in tables:
            for season, kind, rows, teams, players, complete, partial in db.execute(
                "SELECT season,season_type,count(*),count(DISTINCT team_id),count(DISTINCT player_id),"
                "sum(coverage_status='complete'),sum(coverage_status='partial') "
                "FROM team_season_appearances GROUP BY season,season_type"
            ):
                appearances_by_season[str(season)][str(kind)] = {
                    "rows": int(rows), "teams_observed": int(teams), "players_observed": int(players),
                    "complete_rows": int(complete or 0), "partial_rows": int(partial or 0),
                }
        snapshot_summary = None
        if "team_roster_snapshots" in tables:
            snapshot_summary = {
                "rows": int(db.execute("SELECT count(*) FROM team_roster_snapshots").fetchone()[0]),
                "coverage_by_status": {
                    str(status): int(count) for status, count in db.execute(
                        "SELECT coverage_status,count(*) FROM team_roster_snapshots GROUP BY coverage_status"
                    )
                },
            }

    legacy_archive = None
    if COMPRESSED.is_file():
        with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as target:
            staged = Path(target.name)
            with gzip.open(COMPRESSED, "rb") as source:
                shutil.copyfileobj(source, target)
        try:
            with closing(sqlite3.connect(staged.as_uri() + "?mode=ro", uri=True)) as source_db:
                compressed_counts = {
                    table: int(source_db.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
                    for table in ("player", "game_history", "standings", "playoffs_history")
                }
                game_seasons = counts_by_season(source_db, "game_history", "season")
                payload_players = int(source_db.execute(
                    "SELECT count(*) FROM player WHERE career_payload IS NOT NULL AND length(career_payload)>2"
                ).fetchone()[0])
        finally:
            staged.unlink()

        legacy_archive = {
            "path": str(COMPRESSED.relative_to(ROOT)),
            "sha256": hashlib.sha256(COMPRESSED.read_bytes()).hexdigest(),
            "row_counts": compressed_counts,
            "game_history_seasons": game_seasons,
            "players_with_payload": payload_players,
            "source_verified": False,
            "import_approved": False,
            "reason": "Season mapping and row authenticity require independent verification before import.",
        }

    nbadb_inventory = None
    if NBADB.exists() and NBADB.stat().st_size == 2_349_588_480:
        actual_hash = file_sha256(NBADB)
        if actual_hash != NBADB_SHA256:
            raise ValueError("Staged nbadb snapshot differs from inspected version")
        with closing(sqlite3.connect(NBADB.as_uri() + "?mode=ro", uri=True)) as source_db:
            nbadb_tables = {row[0] for row in source_db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
            observed_teams: dict[str, dict[str, str]] = defaultdict(dict)
            for season_id, team_id, team_name in source_db.execute(
                "SELECT season_id,team_id_home,team_name_home FROM game WHERE season_type='Regular Season' "
                "UNION SELECT season_id,team_id_away,team_name_away FROM game WHERE season_type='Regular Season'"
            ):
                if season_id and len(str(season_id)) == 5 and str(season_id).startswith("2"):
                    year = int(str(season_id)[1:])
                    label = f"{year}-{(year + 1) % 100:02d}"
                    observed_teams[label][str(team_id)] = str(team_name)
            nbadb_inventory = {
                "path": str(NBADB.relative_to(ROOT)),
                "dataset_version": 238,
                "sha256": actual_hash,
                "source_integrity_verified": True,
                "table_count": len(nbadb_tables),
                "has_player_season_table": any("player_season" in name for name in nbadb_tables),
                "regular_season_teams_observed": {
                    season: dict(sorted(teams.items()))
                    for season, teams in sorted(observed_teams.items())
                },
                "source_verified": False,
                "import_approved": False,
                "reason": "Version 238 has no player-season or player-game table; game rows alone cannot prove complete rosters or career shooting totals.",
            }

    seasons: dict[str, dict[str, object]] = defaultdict(dict)
    for table, season_counts in sources.items():
        for season, count in season_counts.items():
            seasons[season][table] = count
    season_plan = json.loads((ROOT / "docs" / "player_season_import_plan.json").read_text(encoding="utf-8"))
    data = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "Inventory only; row counts do not establish accuracy, completeness or historical team identity.",
        "working_database": str(DATABASE.relative_to(ROOT)),
        "player_career": {
            "total_rows": career[0],
            "rows_with_games": career[1] or 0,
            "rows_with_games_fg_ft_percentages": career[2] or 0,
            "career_source_v56_rows": career[3] or 0,
            "official_nba_source_payload_rows": career[4] or 0,
            "source_verified": False,
            "source_note": "Source-tagged rows are traceable to the audited CSV; the full set is not independently certified player by player.",
        },
        "team_season_participation_tables_present": season_tables,
        "team_season_appearances_import": {
            "source": season_plan["source"], "source_version": season_plan["version"],
            "source_sha256": season_plan["source_sha256"],
            "staged_sha256": season_plan["staged_sha256"],
            "rows": sum(kind["rows"] for season in appearances_by_season.values() for kind in season.values()),
            "seasons": len(appearances_by_season), "by_season_and_competition": appearances_by_season,
            "coverage_note": "complete marks a season/team whose distinct game catalog matches the independent catalog; it is not proof that every player-stat line is error-free.",
        },
        "team_roster_snapshots": snapshot_summary or {"rows": 0},
        "seasons": {
            season: {
                "observed_rows": dict(sorted(observed.items())),
                "participation": appearances_by_season.get(season, {}),
                "regular_season_participants": appearances_by_season.get(season, {}).get("Regular Season", "missing"),
                "playoff_participants": appearances_by_season.get(season, {}).get("Playoffs", "missing"),
                "preseason_participants": appearances_by_season.get(season, {}).get("Preseason", "missing"),
                "roster_snapshot": "missing",
                "actual_teams_verified": False,
                "source_verified": bool(appearances_by_season.get(season)),
                "coverage_status": "partial" if any(
                    kind["partial_rows"] for kind in appearances_by_season.get(season, {}).values()
                ) else ("observed" if appearances_by_season.get(season) else "incomplete"),
            }
            for season, observed in sorted(seasons.items())
        },
        "bundled_nba_sqlite_gz": legacy_archive,
        "nbadb_v238": nbadb_inventory,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Manifest: {len(seasons)} seasons; {len(season_tables)} participant/snapshot tables")


if __name__ == "__main__":
    main()
