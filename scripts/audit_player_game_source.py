"""Summarize the pinned game source without importing unverified player rows."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "nba_bot/data/staging/eoinamoore-v515-PlayerStatistics.csv"
GAMES = ROOT / "nba_bot/data/staging/eoinamoore-v515-Games.csv"
OUTPUT = ROOT / "docs/player_game_source_audit.json"


def main() -> None:
    game_catalog = {}
    with GAMES.open(encoding="utf-8", newline="") as games_source:
        for item in csv.DictReader(games_source):
            game_catalog[item["gameId"]] = item
    types = Counter()
    comments = Counter()
    missing = Counter()
    game_ids: dict[tuple[str, str], set[str]] = defaultdict(set)
    teams: dict[tuple[str, str], set[str]] = defaultdict(set)
    player_ids: dict[tuple[str, str], set[str]] = defaultdict(set)
    duplicates = 0
    seen: set[bytes] = set()
    bad_game_ids = Counter()
    year_examples = {}
    played_pairs: set[tuple[str, str]] = set()
    played_points: Counter[tuple[str, str]] = Counter()
    possible_dnp_without_comment = 0
    recovered_team_ids = 0
    rows = 0
    with SOURCE.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            rows += 1
            kind = row["gameType"]
            types[kind] += 1
            comment = row["comment"].strip()
            if comment:
                comments[comment] += 1
            for field in ("personId", "playerteamId", "gameId", "gameDate", "numMinutes"):
                if not row[field].strip():
                    missing[field] += 1
            game_id = row["gameId"].strip()
            team_id = row["playerteamId"].strip()
            if not team_id and game_id in game_catalog:
                game = game_catalog[game_id]
                matches = [game[f"{side}teamId"] for side in ("home", "away")
                           if row["playerteamCity"] == game[f"{side}teamCity"]
                           and row["playerteamName"] == game[f"{side}teamName"]]
                if len(matches) == 1:
                    team_id = matches[0]
                    recovered_team_ids += 1
            if len(game_id) != 8 or not game_id.isdigit():
                bad_game_ids[game_id[:12]] += 1
                continue
            calendar_year = int(row["gameDate"][:4]) if row["gameDate"][:4].isdigit() else None
            candidate_years = (1900 + int(game_id[1:3]), 2000 + int(game_id[1:3]))
            season_year = min(candidate_years, key=lambda value: abs(value - calendar_year)) if calendar_year else None
            if season_year is None or not (1946 <= season_year <= 2026) or abs(calendar_year - season_year) > 2:
                bad_game_ids[game_id[:12]] += 1
                continue
            season = f"{season_year}-{(season_year + 1) % 100:02d}"
            year_examples.setdefault(season, {"game_id": game_id, "date": row["gameDate"][:10]})
            key = (season, kind)
            game_ids[key].add(game_id)
            if team_id:
                teams[key].add(team_id)
            if row["personId"]:
                player_ids[key].add(row["personId"])
            if (row["personId"] and team_id and not comment.upper().startswith(("DNP", "DND", "NWT"))):
                pair = (game_id, team_id)
                played_pairs.add(pair)
                if row["points"]:
                    played_points[pair] += float(row["points"])
                if not row["numMinutes"] and not comment:
                    possible_dnp_without_comment += 1
            triplet = hashlib.blake2b(
                f"{game_id}:{row['personId']}:{team_id}".encode(),
                digest_size=16,
            ).digest()
            if triplet in seen:
                duplicates += 1
            seen.add(triplet)
    seasons = sorted({season for season, _ in game_ids})
    catalog_games = Counter()
    catalog_missing_players = Counter()
    catalog_missing_team_lines = Counter()
    score_conflicts = Counter()
    for row in game_catalog.values():
        kind = row["gameType"]
        game_id = row["gameId"]
        if len(game_id) != 8 or not game_id.isdigit() or not row["gameDate"][:4].isdigit():
            continue
        calendar_year = int(row["gameDate"][:4])
        candidates = (1900 + int(game_id[1:3]), 2000 + int(game_id[1:3]))
        year = min(candidates, key=lambda value: abs(value - calendar_year))
        season = f"{year}-{(year + 1) % 100:02d}"
        catalog_games[(season, kind)] += 1
        if game_id not in game_ids[(season, kind)]:
            catalog_missing_players[(season, kind)] += 1
        for side in ("home", "away"):
            team_id = row[f"{side}teamId"]
            pair = (game_id, team_id)
            if pair not in played_pairs:
                catalog_missing_team_lines[(season, kind)] += 1
            elif row[f"{side}Score"]:
                try:
                    if int(float(row[f"{side}Score"])) != played_points[pair]:
                        score_conflicts[(season, kind)] += 1
                except ValueError:
                    pass
    payload = {
        "source": "https://www.kaggle.com/datasets/eoinamoore/historical-nba-data-and-player-box-scores",
        "version": 515,
        "sha256": "8e5a33676661c3612bf87f185abb745254b09ab66cfee5aeccb5ae13d538c652",
        "rows": rows,
        "game_types": dict(types),
        "missing": dict(missing),
        "duplicate_game_player_team_rows": duplicates,
        "bad_game_ids": bad_game_ids.most_common(25),
        "comments_top": comments.most_common(25),
        "possible_dnp_without_comment": possible_dnp_without_comment,
        "team_ids_recovered_by_exact_game_identity": recovered_team_ids,
        "seasons": {
            season: {
                "game_counts": {kind: len(game_ids[(season, kind)]) for s, kind in game_ids if s == season},
                "team_counts": {kind: len(teams[(season, kind)]) for s, kind in game_ids if s == season},
                "player_counts": {kind: len(player_ids[(season, kind)]) for s, kind in game_ids if s == season},
                "example": year_examples[season],
                "catalog_game_counts": {kind: catalog_games[(season, kind)] for s, kind in catalog_games if s == season},
                "catalog_games_without_player_rows": {kind: catalog_missing_players[(season, kind)] for s, kind in catalog_games if s == season},
                "catalog_team_games_without_played_players": {kind: catalog_missing_team_lines[(season, kind)] for s, kind in catalog_games if s == season},
                "team_score_conflicts": {kind: score_conflicts[(season, kind)] for s, kind in catalog_games if s == season},
            }
            for season in seasons
        },
    }
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Rows", rows, "seasons", len(seasons), "duplicates", duplicates,
          "missing team", missing["playerteamId"], "bad game IDs", sum(bad_game_ids.values()))


if __name__ == "__main__":
    main()
