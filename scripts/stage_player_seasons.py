"""Aggregate audited game lines into season/team appearances outside the bot DB."""
from __future__ import annotations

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

from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry  # noqa: E402
from bot.schemas.team import TeamSeasonAppearanceDTO  # noqa: E402

SOURCE = ROOT / "nba_bot/data/staging/eoinamoore-v515-PlayerStatistics.csv"
GAMES = ROOT / "nba_bot/data/staging/eoinamoore-v515-Games.csv"
INDEPENDENT = ROOT / "nba_bot/data/staging/nbadb-v238.sqlite"
OUTPUT = ROOT / "nba_bot/data/staging/eoinamoore-v515-season-appearances.jsonl"
PLAN = ROOT / "docs/player_season_import_plan.json"
EXPECTED_SHA256 = "8e5a33676661c3612bf87f185abb745254b09ab66cfee5aeccb5ae13d538c652"
EXPECTED_GAMES_SHA256 = "8b21e7e0ebfe25f1de48c18ec701e08a47974d32be006be044b85b2661dfff29"
FIELDS = {"points": "points", "fgm": "fieldGoalsMade", "fga": "fieldGoalsAttempted",
          "ftm": "freeThrowsMade", "fta": "freeThrowsAttempted"}
TYPES = {"Regular Season": "Regular Season", "Playoffs": "Playoffs", "Preseason": "Preseason"}


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def season_for(game_id: str, date: str) -> str | None:
    if len(game_id) != 8 or not game_id.isdigit() or not date[:4].isdigit():
        return None
    calendar = int(date[:4])
    year = min((1900 + int(game_id[1:3]), 2000 + int(game_id[1:3])),
               key=lambda candidate: abs(candidate - calendar))
    if year < 1946 or year > 2025 or abs(calendar - year) > 2:
        return None
    return f"{year}-{(year + 1) % 100:02d}"


def number(value: str) -> int | None:
    if value == "":
        return None
    numeric = float(value)
    if not numeric.is_integer() or numeric < 0:
        raise ValueError(f"Invalid counting statistic: {value}")
    return int(numeric)


def main() -> None:
    if digest(SOURCE) != EXPECTED_SHA256 or digest(GAMES) != EXPECTED_GAMES_SHA256:
        raise ValueError("Game source differs from audited version")
    catalog = {}
    expected_pairs: dict[tuple[str, str, int], set[str]] = defaultdict(set)
    source_game_ids: dict[tuple[str, str], set[str]] = defaultdict(set)
    with GAMES.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            catalog[row["gameId"]] = row
            kind = TYPES.get(row["gameType"])
            season = season_for(row["gameId"], row["gameDate"])
            if kind and season:
                source_game_ids[(season, kind)].add(row["gameId"])
                for side in ("home", "away"):
                    team_id = row[f"{side}teamId"]
                    if team_id.isdigit():
                        expected_pairs[(season, kind, int(team_id))].add(row["gameId"])

    independent_games: dict[tuple[str, str], set[str]] = defaultdict(set)
    with sqlite3.connect(INDEPENDENT.resolve().as_uri() + "?mode=ro", uri=True) as db:
        for season_id, kind, game_id in db.execute(
            "SELECT season_id,season_type,game_id FROM game WHERE season_type IN ('Regular Season','Playoffs')"
        ):
            if season_id and len(season_id) == 5 and season_id[1:].isdigit():
                year = int(season_id[1:])
                season = f"{year}-{(year + 1) % 100:02d}"
                independent_games[(season, kind)].add(str(int(game_id)))
    independent_match = {
        key: bool(independent_games[key]) and independent_games[key] == games
        for key, games in source_game_ids.items()
    }

    aggregates: dict[tuple[str, str, int, int], dict] = {}
    observed_pairs: dict[tuple[str, str, int], set[str]] = defaultdict(set)
    player_score: Counter[tuple[str, int]] = Counter()
    score_known: set[tuple[str, int]] = set()
    skipped = Counter()
    recovered_team_ids = 0
    with SOURCE.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            kind = TYPES.get(row["gameType"])
            game_id = row["gameId"]
            game = catalog.get(game_id)
            if not kind or game is None or game["gameType"] != row["gameType"]:
                skipped["competition_or_game"] += 1
                continue
            season = season_for(game_id, row["gameDate"])
            if not season or not row["personId"].isdigit():
                skipped["season_or_player_id"] += 1
                continue
            comment = row["comment"].strip().upper()
            if comment.startswith(("DNP", "DND", "NWT")):
                skipped["did_not_play"] += 1
                continue
            if not row["numMinutes"] and not comment and not any(
                number(row[field]) for field in ("points", "assists", "reboundsTotal", "fieldGoalsAttempted", "freeThrowsAttempted")
            ):
                skipped["unproved_appearance"] += 1
                continue
            team_id = row["playerteamId"].strip()
            if not team_id:
                matches = [game[f"{side}teamId"] for side in ("home", "away")
                           if row["playerteamCity"] == game[f"{side}teamCity"]
                           and row["playerteamName"] == game[f"{side}teamName"]]
                if len(matches) == 1:
                    team_id = matches[0]
                    recovered_team_ids += 1
            if not team_id.isdigit() or team_id not in (game["hometeamId"], game["awayteamId"]):
                skipped["team_identity"] += 1
                continue
            team = int(team_id)
            identity = FranchiseLineageRegistry.get_team_identity(team, season)
            if identity.team_name.startswith("Team "):
                skipped["unknown_franchise"] += 1
                continue
            player_id = int(row["personId"])
            name = (row["firstName"] + " " + row["lastName"]).strip()
            if not name:
                skipped["missing_player_name"] += 1
                continue
            key = (season, kind, team, player_id)
            item = aggregates.setdefault(key, {
                "season": season, "season_type": kind, "team_id": team,
                "team_name": identity.team_name, "team_tri": identity.abbreviation,
                "player_id": player_id, "player_name": name,
                "games_played": 0, **{field: 0 for field in FIELDS},
            })
            if item["player_name"] != name:
                raise ValueError(f"Player name conflict for {player_id}: {name}")
            item["games_played"] += 1
            observed_pairs[(season, kind, team)].add(game_id)
            for field, source_field in FIELDS.items():
                value = number(row[source_field])
                if value is None or item[field] is None:
                    item[field] = None
                else:
                    item[field] += value
            points = number(row["points"])
            if points is not None:
                player_score[(game_id, team)] += points
                score_known.add((game_id, team))

    score_conflicts: Counter[tuple[str, str, int]] = Counter()
    for (season, kind, team), ids in expected_pairs.items():
        for game_id in ids:
            game = catalog[game_id]
            side = "home" if int(game["hometeamId"]) == team else "away"
            score = game[f"{side}Score"]
            if (game_id, team) in score_known and score and player_score[(game_id, team)] != int(float(score)):
                score_conflicts[(season, kind, team)] += 1

    shooting_conflicts: Counter[tuple[str, str, int]] = Counter()
    shooting_examples = []
    for (season, kind, team, player), item in aggregates.items():
        for made, attempts in (("fgm", "fga"), ("ftm", "fta")):
            if item[made] is not None and item[attempts] is not None and item[made] > item[attempts]:
                shooting_conflicts[(season, kind, team)] += 1
                if len(shooting_examples) < 20:
                    shooting_examples.append({"season": season, "competition": kind,
                                              "team_id": team, "player_id": player,
                                              "made": made, "made_value": item[made],
                                              "attempts": attempts, "attempts_value": item[attempts]})
                item[made] = None
                item[attempts] = None

    fetched_at = datetime.now(timezone.utc)
    coverage = {}
    with OUTPUT.open("w", encoding="utf-8", newline="\n") as target:
        for key, item in sorted(aggregates.items()):
            season, kind, team, _ = key
            team_key = (season, kind, team)
            missing = len(expected_pairs[team_key] - observed_pairs[team_key])
            complete = (bool(independent_match.get((season, kind))) and missing == 0
                        and score_conflicts[team_key] == 0 and shooting_conflicts[team_key] == 0)
            status = "complete" if complete else "partial"
            coverage[team_key] = {"status": status, "catalog_games": len(expected_pairs[team_key]),
                                  "observed_games": len(observed_pairs[team_key]),
                                  "missing_team_games": missing, "score_conflicts": score_conflicts[team_key],
                                  "shooting_conflicts": shooting_conflicts[team_key]}
            dto = TeamSeasonAppearanceDTO.model_validate({
                **item, "source": "kaggle:eoinamoore/PlayerStatistics.csv",
                "source_version": "515", "fetched_at": fetched_at,
                "coverage_status": status,
            })
            target.write(dto.model_dump_json() + "\n")
    plan = {
        "source": "https://www.kaggle.com/datasets/eoinamoore/historical-nba-data-and-player-box-scores",
        "version": 515, "source_sha256": EXPECTED_SHA256, "games_sha256": EXPECTED_GAMES_SHA256,
        "staged_sha256": digest(OUTPUT),
        "fetched_at_utc": fetched_at.isoformat(), "staged_rows": len(aggregates),
        "seasons": sorted({key[0] for key in aggregates}),
        "competition_counts": dict(Counter(key[1] for key in aggregates)),
        "coverage_team_seasons": {
            f"{season}/{kind}/{team}": value for (season, kind, team), value in sorted(coverage.items())
        },
        "independent_season_game_match": {
            f"{season}/{kind}": match for (season, kind), match in sorted(independent_match.items())
        },
        "team_ids_recovered_by_exact_game_identity": recovered_team_ids,
        "skipped_rows": dict(skipped),
        "shooting_conflict_examples": shooting_examples,
        "working_database_imported": False,
    }
    PLAN.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Staged", len(aggregates), "season/team/player rows across", len(plan["seasons"]),
          "seasons; complete team-seasons", sum(x["status"] == "complete" for x in coverage.values()),
          "partial team-seasons", sum(x["status"] == "partial" for x in coverage.values()),
          "skipped", dict(skipped))


if __name__ == "__main__":
    main()
