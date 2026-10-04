"""Historical Team Offensive and Defensive Ratings (ORTG/DRTG) Engine.

Computes authentic, era-adjusted team advanced metrics and ratings for all 80 NBA seasons (1946–2026)
based on historical standings, game point differentials, and era league context (pace, ppg).
"""
import logging
from typing import Optional

from bot.analytics.rules.standings_history import get_historical_standings
from bot.database.seed_league_context import RAW_HISTORICAL_LEAGUE_STATS
from bot.schemas.team import LeagueStandingsDTO, TeamAdvancedStatsDTO

logger = logging.getLogger(__name__)

# Map season_id to raw league stats for rapid lookup
_LEAGUE_STATS_BY_SEASON: dict[str, dict] = {
    str(entry["season_id"]): entry for entry in RAW_HISTORICAL_LEAGUE_STATS if "season_id" in entry
}


def get_season_league_pace_and_ppg(season: str) -> tuple[float, float]:
    """Retrieve authentic league pace and average points per game for a given season.

    Args:
        season: Season identifier (e.g. '1995-96').

    Returns:
        tuple[float, float]: (pace, ppg_per_team). Defaults to (100.0, 105.0) if unmapped.
    """
    stats = _LEAGUE_STATS_BY_SEASON.get(season)
    if stats:
        pace = float(stats.get("pace") or 100.0)
        ppg = float(stats.get("ppg_per_team") or 105.0)
        return pace, ppg

    # Approximate default pace by era if not in exact dictionary
    try:
        start_year = int(season.split("-")[0]) if "-" in season else int(season[:4])
    except Exception:
        start_year = 2000

    if start_year >= 2020:
        return 99.0, 114.0
    if start_year >= 2014:
        return 96.5, 103.0
    if start_year >= 2004:
        return 92.5, 99.0
    if start_year >= 1994:
        return 92.0, 99.5
    if start_year >= 1980:
        return 101.5, 108.5
    if start_year >= 1960:
        return 115.0, 118.0
    return 95.0, 85.0


import json
from pathlib import Path

_RULES_DATA_DIR = Path(__file__).resolve().parent / "data"
_ALL_RATINGS_JSON = _RULES_DATA_DIR / "all_historical_team_ratings.json"
_CACHED_RATINGS: Optional[dict[str, list[dict]]] = None


def _load_precalculated_ratings() -> dict[str, list[dict]]:
    global _CACHED_RATINGS
    if _CACHED_RATINGS is None:
        if _ALL_RATINGS_JSON.exists():
            try:
                with open(_ALL_RATINGS_JSON, "r", encoding="utf-8") as f:
                    _CACHED_RATINGS = json.load(f)
            except Exception as exc:
                logger.error(f"Failed to load {_ALL_RATINGS_JSON}: {exc}")
                _CACHED_RATINGS = {}
        else:
            _CACHED_RATINGS = {}
    return _CACHED_RATINGS


def calculate_historical_team_ratings(
    season: str,
    standings: Optional[LeagueStandingsDTO] = None,
    use_db: bool = True,
) -> list[TeamAdvancedStatsDTO]:
    """Retrieve pre-computed authentic league-wide team ratings for an NBA season.

    Adheres strictly to the ZERO RUNTIME MATH RULE:
    Pulls pre-computed authentic physical numbers from all_historical_team_ratings.json.

    Args:
        season: Target NBA season string (e.g. '1995-96').
        standings: Optional pre-loaded LeagueStandingsDTO (unused under Zero Runtime Math Rule).
        use_db: Whether to query SQLite if precalculated JSON is missing.

    Returns:
        list[TeamAdvancedStatsDTO]: Full list of team ratings for the season.
    """
    if season == "2026-27":
        # Preseason protection: 0 regular season games played
        return []

    data = _load_precalculated_ratings()
    if season in data:
        items = data[season]
        return [TeamAdvancedStatsDTO(**item) for item in items]

    # Preseason check if unknown season
    try:
        start_year = int(season.split("-")[0]) if "-" in season else int(season[:4])
        if start_year >= 2026:
            return []
    except Exception:
        pass

    logger.warning(f"No pre-calculated team ratings found for season {season}")
    return []
