"""Stable operation schemas and request identities, independent of I/O."""

import json
from collections.abc import Mapping
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from pydantic import JsonValue, TypeAdapter

from bot.schemas.archive import (
    AllDefensiveTeamDTO,
    AllNBATeamDTO,
    AllRookieTeamDTO,
    AllStarGameSummaryDTO,
    SeasonDraftDTO,
    SeasonPlayoffsSummaryDTO,
)
from bot.schemas.finance import FinancialLedger
from bot.schemas.leaders import LeagueLeadersDTO
from bot.schemas.player_game_batch import PlayerGameBatch
from bot.schemas.scoreboard import GameBoxScoreDTO, ScoreboardDTO
from bot.schemas.stats import (
    GameLogEntryDTO,
    PlayerAdvancedStatsDTO,
    PlayerBioDTO,
    PlayerCareerStatsDTO,
    PlayerSeasonStatsDTO,
    PlayerSeasonSummaryDTO,
)
from bot.schemas.team import (
    LeagueStandingsDTO,
    TeamAdvancedStatsDTO,
    TeamMetadataDTO,
    TeamRosterDTO,
)

RESULT_TYPES: dict[str, object] = {
    "get_financial_ledger": FinancialLedger,
    "get_player_game_batch": PlayerGameBatch,
    "get_team_metadata": TeamMetadataDTO,
    "get_active_player_stats": dict[int, PlayerSeasonStatsDTO],
    "get_active_player_advanced": dict[int, PlayerAdvancedStatsDTO],
    "get_league_leaders": LeagueLeadersDTO,
    "get_player_bio": PlayerBioDTO,
    "get_current_season_stats": PlayerSeasonStatsDTO | None,
    "get_career_stats": PlayerCareerStatsDTO | None,
    "get_seasons_list": list[PlayerSeasonSummaryDTO],
    "get_season_detail": PlayerSeasonStatsDTO | None,
    "get_game_log": list[GameLogEntryDTO],
    "get_advanced_stats": PlayerAdvancedStatsDTO | None,
    "get_team_roster": TeamRosterDTO | None,
    "get_standings": LeagueStandingsDTO | None,
    "get_playoffs_summary": SeasonPlayoffsSummaryDTO,
    "get_team_stats": TeamAdvancedStatsDTO | None,
    "get_league_team_ratings": list[TeamAdvancedStatsDTO],
    "get_historical_all_nba": list[AllNBATeamDTO],
    "get_all_star_game_summary": AllStarGameSummaryDTO,
    "get_all_rookie_team": AllRookieTeamDTO | None,
    "get_all_defensive_team": AllDefensiveTeamDTO | None,
    "get_draft_history": SeasonDraftDTO | None,
    "get_scoreboard": ScoreboardDTO,
    "get_game_box_score": GameBoxScoreDTO,
    "get_scoreboard_fallback": ScoreboardDTO,
    "get_game_box_score_fallback": GameBoxScoreDTO,
}


@lru_cache(maxsize=64)
def _adapter_for_type(result_type: Any) -> TypeAdapter[Any]:
    """Cache immutable validation schemas, never validated values."""
    return TypeAdapter(result_type)


def result_adapter(operation: str) -> TypeAdapter[Any]:
    # Resolve the type each time: an updated registry must use its new schema.
    return _adapter_for_type(RESULT_TYPES[operation])


def current_season() -> str:
    today = datetime.now(timezone.utc)
    year = today.year if today.month >= 7 else today.year - 1
    return f"{year}-{(year + 1) % 100:02d}"


def archival_request(operation: str, arguments: Mapping[str, JsonValue]) -> bool:
    period = arguments.get("season") or arguments.get("season_id")
    return operation in {
        "get_seasons_list",
        "get_season_detail",
        "get_draft_history",
        "get_playoffs_summary",
        "get_historical_all_nba",
        "get_all_rookie_team",
        "get_all_defensive_team",
        "get_all_star_game_summary",
    } or bool(isinstance(period, str) and period < current_season())


def request_key(operation: str, arguments: Mapping[str, JsonValue]) -> str:
    if operation not in RESULT_TYPES:
        raise ValueError("unsupported screen operation")
    # Current player datasets have no season argument, but cannot carry across a season boundary.
    period = (
        current_season()
        if operation in ("get_current_season_stats", "get_advanced_stats")
        else ""
    )
    key = (
        operation
        + ":"
        + period
        + ":"
        + json.dumps(dict(arguments), sort_keys=True, separators=(",", ":"))
    )
    if len(key) > 300:
        raise ValueError("invalid data key")
    return key
