"""Pinned CSV-derived observations; a last game never proves end-of-season membership."""
from functools import lru_cache
import json
from pathlib import Path
from bot.database.repositories.season_roster import participation_exclusions

CONTEXT_PATH = Path(__file__).resolve().parents[2] / "data/season_player_context.json"


@lru_cache(maxsize=1)
def context():
    if not CONTEXT_PATH.exists():
        return None
    data = json.loads(CONTEXT_PATH.read_text(encoding="utf-8"))
    pinned = participation_exclusions()
    if data.get("source_sha256") != pinned["source_sha256"]:
        raise ValueError("unrecognized season context source")
    return data


def blocked(player_id, season, season_type):
    return any(r["player_id"] == player_id and r["season"] == season and
        r["season_type"] == season_type for r in participation_exclusions()["exclusions"])


def position_for(player_id, team_id, season, season_type="Regular Season"):
    if blocked(player_id, season, season_type):
        return None
    data = context()
    if data is None:
        return None
    values = data["positions"].get(f"{season}|{season_type}|{team_id}|{player_id}")
    return "/".join(values) if values else None


def last_game(player_id, season, season_type="Regular Season"):
    if blocked(player_id, season, season_type):
        return None
    data = context()
    return data["last_games"].get(f"{season}|{season_type}|{player_id}") if data else None
