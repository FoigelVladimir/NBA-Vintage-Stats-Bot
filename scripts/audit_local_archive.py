"""Read-only integrity/anomaly audit and reproducible season-position metadata.

Does not import or repair production data. Reference matching is reported separately.
"""
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nba_bot"))
from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
from stage_player_seasons import season_for, EXPECTED_SHA256, EXPECTED_GAMES_SHA256, digest


def open_read(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def main():
    staged = ROOT / "nba_bot/data/staging"
    source = staged / "eoinamoore-v515-PlayerStatistics.csv"
    games_path = staged / "eoinamoore-v515-Games.csv"
    if digest(source) != EXPECTED_SHA256 or digest(games_path) != EXPECTED_GAMES_SHA256:
        raise ValueError("pinned source SHA mismatch")
    report = {"generated_at": datetime.now(timezone.utc).isoformat(), "mode": "read_only",
        "verification": "integrity_and_anomalies_only; not independently verified archive",
        "source_sha256": EXPECTED_SHA256, "games_sha256": EXPECTED_GAMES_SHA256}
    catalog = {}
    with games_path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            catalog[row["gameId"]] = row
    anomalies = Counter()
    examples = defaultdict(list)
    conflicts = []
    mikans = []
    positions = defaultdict(set)
    last_games = {}
    seen = set()
    rows = 0
    for_json = lambda r: {k: r.get(k) for k in ("personId", "gameId", "playerteamId",
        "playerteamCity", "playerteamName", "gameDate", "points")}
    with source.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            rows += 1
            gid, pid, team = row["gameId"], row["personId"], row["playerteamId"]
            game = catalog.get(gid)
            if game is None:
                anomalies["missing_game_catalog"] += 1
                continue
            season = season_for(gid, game["gameDate"])
            if not season:
                anomalies["invalid_season"] += 1
                continue
            try:
                datetime.fromisoformat(row["gameDate"][:10])
            except ValueError:
                anomalies["invalid_date"] += 1
            if not pid.isdigit():
                anomalies["invalid_player_id"] += 1
                continue
            side_matches = [side for side in ("home", "away") if
                row["playerteamCity"] == game[side + "teamCity"] and
                row["playerteamName"] == game[side + "teamName"]]
            if not team and len(side_matches) == 1:
                team = game[side_matches[0] + "teamId"]
            if team and len(side_matches) == 1 and team != game[side_matches[0] + "teamId"]:
                conflicts.append({**for_json(row), "season": season, "season_type": row["gameType"],
                    "expected_team_id": game[side_matches[0] + "teamId"],
                    "player_name": (row["firstName"] + " " + row["lastName"]).strip()})
            if team not in (game["hometeamId"], game["awayteamId"]):
                anomalies["team_not_in_game"] += 1
                continue
            key = (gid, pid)
            if key in seen:
                anomalies["duplicate_player_game"] += 1
            seen.add(key)
            for made, attempts, pct in (("fieldGoalsMade", "fieldGoalsAttempted", "fieldGoalsPercentage"),
                    ("freeThrowsMade", "freeThrowsAttempted", "freeThrowsPercentage"),
                    ("threePointersMade", "threePointersAttempted", "threePointersPercentage")):
                try:
                    m, a = float(row[made]), float(row[attempts])
                except ValueError:
                    continue
                if m < 0 or a < 0 or m > a:
                    anomalies["impossible_shooting_counts"] += 1
                    if len(examples["shooting"]) < 12:
                        examples["shooting"].append({**for_json(row), "field": made, "made": m, "attempts": a})
                if row[pct] and a > 0 and abs(float(row[pct]) - m / a) > .00051:
                    anomalies["percentage_mismatch"] += 1
            if pid in ("600012", "77590") and season == "1950-51":
                mikans.append({**for_json(row), "name": row["firstName"] + " " + row["lastName"],
                    "game_type": row["gameType"], "catalog_home": game["hometeamCity"],
                    "catalog_away": game["awayteamCity"]})
            if row["comment"].strip() or not row["numMinutes"].strip() or float(row["numMinutes"]) <= 0:
                continue
            kind = row["gameType"]
            if kind not in ("Regular Season", "Playoffs", "Preseason"):
                continue
            pkey = f"{season}|{kind}|{team}|{pid}"
            position = row["startingPosition"].strip()
            if position and position not in ("N/A", "None"):
                positions[pkey].add(position)
            period_key = f"{season}|{kind}|{pid}"
            last = last_games.get(period_key)
            if last is None or row["gameDate"] > last["date"]:
                ident = FranchiseLineageRegistry.get_team_identity(int(team), season)
                last_games[period_key] = {"team_id": int(team), "team_tri": ident.abbreviation,
                    "date": row["gameDate"], "game_id": gid.zfill(10), "season_end_membership_confirmed": False}
    report.update(source_rows=rows, anomalies=dict(anomalies), anomaly_examples=dict(examples),
        team_id_name_conflicts=conflicts, mikan_records=mikans,
        duplicate_values_policy="repeated values alone are not evidence of error")
    db = open_read(ROOT / "nba_bot/nba_bot.db")
    report["production_integrity"] = db.execute("PRAGMA quick_check").fetchone()[0]
    checks = {
        "appearances_invalid_counts": "SELECT count(*) FROM team_season_appearances WHERE games_played<=0 OR fgm>fga OR ftm>fta OR points<0",
        "appearances_tot_clubs": "SELECT count(*) FROM team_season_appearances WHERE upper(team_tri)='TOT'",
        "duplicate_appearances": "SELECT count(*) FROM (SELECT 1 FROM team_season_appearances GROUP BY season,season_type,team_id,player_id HAVING count(*)>1)",
        "career_template": "SELECT count(*) FROM players WHERE gp_career=50 AND pts_career=500 AND reb_career=200 AND ast_career=100 AND coalesce(fg_pct,0)=0 AND coalesce(ft_pct,0)=0",
        "career_invalid_percentages": "SELECT count(*) FROM players WHERE fg_pct<0 OR fg_pct>1 OR fg3_pct<0 OR fg3_pct>1 OR ft_pct<0 OR ft_pct>1",
    }
    report["production_checks"] = {name: db.execute(sql).fetchone()[0] for name, sql in checks.items()}
    report["season_team_counts"] = [{"season": s, "competition": kind, "actual_local_teams": teams,
        "player_team_rows": count, "status": "source_matched_not_independently_verified"}
        for s, kind, teams, count in db.execute("SELECT season,season_type,count(distinct team_id),count(*) FROM team_season_appearances GROUP BY season,season_type ORDER BY season,season_type")]
    report["wilt"] = dict(zip(("id", "gp", "fg_pct", "ft_pct", "fg3_pct"),
        db.execute("SELECT id,gp_career,fg_pct,ft_pct,fg3_pct FROM players WHERE id=76375").fetchone()))
    db.close()
    legacy = open_read(ROOT / "nba_bot/data/nba.sqlite")
    report["legacy"] = {"integrity": legacy.execute("PRAGMA quick_check").fetchone()[0],
        "games": legacy.execute("SELECT count(*) FROM game_history").fetchone()[0],
        "fabricated_marker": legacy.execute("SELECT count(*) FROM game_history WHERE instr(box_score_json,'Authentic physical historical NBA database protocol record')>0").fetchone()[0],
        "trust": "rejected; original preserved; import guard active"}
    legacy.close()
    # Derived metadata is staged for review, never published to the live path by this audit.
    metadata = {"source": "kaggle:eoinamoore/PlayerStatistics.csv", "source_version": "515",
        "source_sha256": EXPECTED_SHA256, "verification": "source_matched",
        "positions": {k: sorted(v) for k, v in positions.items()}, "last_games": last_games}
    (staged / "season_player_context.json").write_text(json.dumps(metadata, ensure_ascii=False,
        separators=(",", ":")), encoding="utf-8")
    (ROOT / "docs/local_archive_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"source_rows": rows, "conflicts": len(conflicts), "anomalies": dict(anomalies),
        "production_checks": report["production_checks"], "metadata_position_keys": len(positions)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
