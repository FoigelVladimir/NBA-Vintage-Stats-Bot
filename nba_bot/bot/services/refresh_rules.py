"""Pure refresh rules shared by direct and durable background execution."""
from bot.utils.season import current_season


def allows_participant_refresh(game_id: str) -> bool:
    return bool(game_id) and not game_id.startswith("001")


def participant_ids(box) -> set[int]:
    value = box if isinstance(box, dict) else box.model_dump()
    return {p["player_id"] for side in ("home_team", "away_team")
            for p in value[side].get("all_players", [])
            if p.get("player_id") and not p.get("is_dnp")
            and str(p.get("minutes", "0")).upper() != "DNP"}


def watched_games(games: dict[str, float], now: float, window: float = 180) -> dict[str, float]:
    return {key: stamp for key, stamp in games.items() if stamp >= now - window}


def player_requests(player_id: int, *, operations=("get_career_stats",), game_id=None):
    requests = [(operation, {"player_id": player_id}) for operation in operations]
    if game_id is not None:
        requests.append(("get_game_log", {"player_id": player_id, "limit": 100,
            "season": current_season(),
            "season_type": "Playoffs" if game_id.startswith("004") else "Regular Season"}))
    return requests


def league_requests():
    season = current_season()
    return [("get_standings", {"season": season}),
            ("get_league_team_ratings", {"season": season, "force_refresh": False})]
