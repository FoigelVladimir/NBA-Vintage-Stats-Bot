"""Repair known archive defects, with a consistent SQLite backup before writes.

Repairs the legacy career template and twelve source-checked championship records;
an explicit option restores two independently verified careers. Default mode is
read-only. No seeding or dataset generation runs.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3


ROOT = Path(__file__).resolve().parents[1]
VERIFIED_YEARS = {
    109: {"1994", "1995", "2000", "2001", "2002", "2005", "2007"},
    70: {"1996", "1997", "1998", "1999", "2003"},
}
LEGACY_WHERE = (
    "gp_career = 50 AND pts_career = 500 AND reb_career = 200 AND ast_career = 100 "
    "AND (fg_pct IS NULL OR fg_pct = 0) "
    "AND (fg3_pct IS NULL OR fg3_pct = 0) AND (ft_pct IS NULL OR ft_pct = 0)"
)


def verified_records(database, kind):
    """Read explicit repair evidence from this database, never retired catalogs."""
    with closing(sqlite3.connect(Path(database).resolve().as_uri() + '?mode=ro', uri=True)) as source:
        if not source.execute("SELECT 1 FROM sqlite_master WHERE name='archive_verified_repairs'").fetchone():
            raise ValueError('No source-linked repair evidence in the database; use archive importers')
        records = source.execute('SELECT record_json,source_sha256 FROM archive_verified_repairs WHERE kind=?', (kind,)).fetchall()
        if not records or any(not sha or len(sha) != 64 for _, sha in records):
            raise ValueError('Repair evidence is missing or has no source hash')
        return [json.loads(raw) for raw, _ in records]


def repair_database(database: Path, backup_directory: Path, *, apply: bool = False) -> dict[str, object]:
    """Validate the plan, back up the complete database, then apply atomically."""
    database = database.resolve(strict=True)
    records = [row for row in verified_records(database, 'championship')
               if row['player_id'] in VERIFIED_YEARS
               and row['champion_year'] in VERIFIED_YEARS[row['player_id']]]
    if len(records) != 12 or {
        (row["player_id"], row["champion_year"]) for row in records
    } != {(player, year) for player, years in VERIFIED_YEARS.items() for year in years}:
        raise ValueError("Verified championship records are incomplete or duplicated")

    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as source:
        for row in records:
            champion = source.execute(
                "SELECT champion_team_id FROM season_archives WHERE season_id = ?", (row["season"],)
            ).fetchone()
            if champion is None or champion[0] != row["team_id"]:
                raise ValueError("Championship record disagrees with the season archive")
        template_count = source.execute(f"SELECT count(*) FROM players WHERE {LEGACY_WHERE}").fetchone()[0]
        missing = [row for row in records if not source.execute(
            "SELECT 1 FROM historical_champion_rosters WHERE season=? AND player_id=? AND team_id=?",
            (row["season"], row["player_id"], row["team_id"]),
        ).fetchone()]
        result: dict[str, object] = {"legacy_careers": template_count, "missing_championships": len(missing)}
        if not apply or (template_count == 0 and not missing):
            return result
        backup_directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = backup_directory / f"{database.stem}-{stamp}.db"
        with closing(sqlite3.connect(backup)) as destination:
            source.backup(destination)
        result["backup"] = str(backup.resolve())

    with closing(sqlite3.connect(database.as_uri() + "?mode=rw", uri=True)) as connection:
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "UPDATE players SET gp_career=NULL, pts_career=NULL, reb_career=NULL, ast_career=NULL, "
                "fg_pct=NULL, fg3_pct=NULL, ft_pct=NULL, career_payload=NULL "
                f"WHERE {LEGACY_WHERE}"
            )
            for row in missing:
                connection.execute(
                    "INSERT INTO historical_champion_rosters "
                    "(season,champion_year,team_id,team_name,player_id,player_name) "
                    "SELECT ?,?,?,?,?,? WHERE NOT EXISTS "
                    "(SELECT 1 FROM historical_champion_rosters WHERE season=? AND player_id=? AND team_id=?)",
                    (row["season"], row["champion_year"], row["team_id"], row["team_name"],
                     row["player_id"], row["player_name"], row["season"], row["player_id"], row["team_id"]),
                )
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--verified-careers", action="store_true", help="Restore two independently verified career records")
    parser.add_argument("--backup-directory", type=Path, default=ROOT / "backups")
    arguments = parser.parse_args()
    if arguments.verified_careers:
        result = restore_verified_careers(arguments.database, arguments.backup_directory, apply=arguments.apply)
    else:
        result = repair_database(arguments.database, arguments.backup_directory, apply=arguments.apply)
    print(json.dumps(result))


def restore_verified_careers(database: Path, backup_directory: Path, *, apply: bool = False) -> dict[str, object]:
    """Restore only existing matching identities from the source-linked manifest."""
    database = database.resolve(strict=True)
    records = verified_records(database, 'career')
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as source:
        for record in records:
            name = source.execute("SELECT full_name FROM players WHERE id=?", (record["player_id"],)).fetchone()
            if name != (record["name"],):
                raise ValueError("Verified career does not match the existing player identity")
        result: dict[str, object] = {"verified_careers": len(records)}
        if not apply:
            return result
        backup_directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = backup_directory / f"{database.stem}-careers-{stamp}.db"
        with closing(sqlite3.connect(backup)) as target:
            source.backup(target)
        result["backup"] = str(backup.resolve())
    with closing(sqlite3.connect(database.as_uri() + "?mode=rw", uri=True)) as connection:
        try:
            connection.execute("BEGIN IMMEDIATE")
            for record in records:
                totals = record["totals"]
                payload = {"resultSets": [{"name": "CareerTotalsRegularSeason", "headers": list(totals),
                                          "rowSet": [list(totals.values())]}]}
                connection.execute(
                    "UPDATE players SET gp_career=?, pts_career=?, reb_career=?, ast_career=?, "
                    "fg_pct=?, fg3_pct=?, ft_pct=?, height=?, career_payload=? WHERE id=? AND full_name=?",
                    (totals["GP"], totals["PTS"], totals["REB"], totals["AST"], totals["FG_PCT"],
                     totals["FG3_PCT"], totals["FT_PCT"], record["height"], json.dumps(payload),
                     record["player_id"], record["name"]),
                )
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
    return result


if __name__ == "__main__":
    main()
