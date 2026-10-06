"""Match verified regular-season totals to retired local player identities without DB writes."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "nba_bot/data/staging/sumitrodatta-v56-Player-Totals.csv"
OUTPUT = ROOT / "docs/career_source_audit.json"
EXPECTED_SHA256 = "1c081cd7f9c694755ea2210c3426e709540afedc31c1bf781456f3df4b7582b2"
DB = ROOT / "nba_bot/nba_bot.db"
FIELDS = ("g", "pts", "trb", "ast", "fg", "fga", "x3p", "x3pa", "ft", "fta", "mp")
SUMMARY_TEAMS = {"TOT", "2TM", "3TM", "4TM", "5TM"}


def integer(value: str | None) -> int | None:
    if value is None or value.strip().upper() in ("", "NA", "N/A"):
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def name_key(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().casefold()
    return "".join(char for char in normalized if char.isalnum())


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def source_careers():
    seasons: dict[tuple[str, str, str], list[dict]] = {}
    with SOURCE.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            if row.get("lg") != "NBA":
                continue
            seasons.setdefault((row["player_id"], row["player"], row["season"]), []).append(row)
    careers: dict[tuple[str, str], dict] = {}
    for (source_id, name, _season), rows in seasons.items():
        summary = [row for row in rows if row.get("team", "").upper() in SUMMARY_TEAMS]
        chosen = summary if summary else rows
        season_values = {}
        for field in FIELDS:
            parsed = [integer(row.get(field)) for row in chosen]
            season_values[field] = sum(parsed) if parsed and all(value is not None for value in parsed) else None
        career = careers.setdefault((source_id, name), {"player_id": source_id, "name": name,
                                                         "seasons": 0, **{field: 0 for field in FIELDS},
                                                         "_unknown": set()})
        career["seasons"] += 1
        for field in FIELDS:
            if season_values[field] is None:
                career["_unknown"].add(field)
            elif field not in career["_unknown"]:
                career[field] += season_values[field]
    for career in careers.values():
        for field in career.pop("_unknown"):
            career[field] = None
    return list(careers.values())


def main() -> None:
    actual_hash = sha256_file(SOURCE)
    if actual_hash != EXPECTED_SHA256:
        raise ValueError(f"Career source SHA-256 mismatch: {actual_hash}")
    source_rows = source_careers()
    source_by_name: dict[str, list[dict]] = {}
    for row in source_rows:
        source_by_name.setdefault(name_key(row["name"]), []).append(row)

    with sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        db_rows = connection.execute(
            "SELECT id, full_name, is_active, gp_career, pts_career, reb_career, ast_career, "
            "fg_pct, fg3_pct, ft_pct FROM players WHERE is_active=0"
        ).fetchall()

    candidates = []
    conflicts = []
    ambiguous = []
    unmatched = []
    exact_totals = 0
    already_complete = 0
    for player in db_rows:
        name = player["full_name"]
        options = source_by_name.get(name_key(name), [])
        if len(options) > 1:
            ambiguous.append({"player_id": player["id"], "name": name,
                              "source_ids": [option["player_id"] for option in options]})
            continue
        if not options:
            unmatched.append({"player_id": player["id"], "name": name})
            continue
        source = options[0]
        comparison_fields = {
            "gp_career": "g", "pts_career": "pts", "reb_career": "trb", "ast_career": "ast",
        }
        is_legacy_template = tuple(player[field] for field in comparison_fields) == (50, 500, 200, 100)
        comparisons = {field: source[source_field] for field, source_field in comparison_fields.items()}
        mismatches = []
        for field, value in comparisons.items():
            old = player[field]
            if not is_legacy_template and old is not None and value is not None and abs(float(old) - value) > 0.01:
                mismatches.append({"field": field, "database": old, "source": value})
        source_fg = source["fg"] / source["fga"] if source["fg"] is not None and source["fga"] else None
        source_ft = source["ft"] / source["fta"] if source["ft"] is not None and source["fta"] else None
        source_fg3 = source["x3p"] / source["x3pa"] if source["x3p"] is not None and source["x3pa"] else None
        for field, value in (("fg_pct", source_fg), ("ft_pct", source_ft), ("fg3_pct", source_fg3)):
            old = player[field]
            if old is not None and value is not None and abs(float(old) - value) > 0.0015:
                mismatches.append({"field": field, "database": old, "source": round(value, 6)})
        if mismatches:
            conflicts.append({"player_id": player["id"], "name": name,
                              "source_player_id": source["player_id"], "mismatches": mismatches})
            continue
        exact_counts = (not is_legacy_template) and all(
            player[field] is not None and value is not None and abs(float(player[field]) - value) <= 0.01
            for field, value in comparisons.items()
        )
        if exact_counts:
            exact_totals += 1
        missing = [field for field, value in comparisons.items()
                   if (player[field] is None or is_legacy_template) and value is not None]
        missing += [field for field, value in (("fg_pct", source_fg), ("fg3_pct", source_fg3), ("ft_pct", source_ft))
                    if player[field] is None and value is not None]
        if not missing:
            already_complete += 1
            continue
        candidates.append({
            "player_id": player["id"], "name": name, "source_player_id": source["player_id"],
            "source_seasons": source["seasons"], "league": "NBA",
            "gp_career": source["g"], "pts_career": source["pts"],
            "reb_career": source["trb"], "ast_career": source["ast"],
            "fg_pct": round(source_fg, 8) if source_fg is not None else None,
            "fg3_pct": round(source_fg3, 8) if source_fg3 is not None else None,
            "ft_pct": round(source_ft, 8) if source_ft is not None else None,
            "fgm": source["fg"], "fga": source["fga"], "fg3m": source["x3p"],
            "fg3a": source["x3pa"], "ftm": source["ft"], "fta": source["fta"],
            "minutes": source["mp"], "missing_fields_to_fill": missing,
        })

    report = {
        "source": "https://www.kaggle.com/datasets/sumitrodatta/nba-aba-baa-stats",
        "source_file": "Player Totals.csv", "version": 56, "license": "CC0: Public Domain",
        "source_sha256": actual_hash, "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_player_league_records": len(source_rows), "local_retired_players": len(db_rows),
        "uniquely_matched_updates": len(candidates), "exact_existing_total_matches": exact_totals,
        "already_complete_matches": already_complete, "conflicts": conflicts,
        "ambiguous_names": ambiguous, "unmatched_local_players": unmatched,
        "candidate_updates": candidates,
    }
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in (
        "source_player_league_records", "local_retired_players", "uniquely_matched_updates",
        "exact_existing_total_matches", "already_complete_matches", "conflicts",
        "ambiguous_names", "unmatched_local_players")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
