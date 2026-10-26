"""Shared immutable update rules, independent of the scheduler and database."""
from dataclasses import dataclass


@dataclass(frozen=True)
class RefreshPolicy:
    source: str
    interval_seconds: int
    priority: int = 5
    timeout_seconds: int = 10
    attempts: int = 3
    fallback: str | None = None


WEEK = 7 * 86400
POLICIES = {
    "get_player_bio": RefreshPolicy("nba_stats", WEEK),
    "get_career_stats": RefreshPolicy("nba_stats", WEEK, attempts=4),
    "get_team_roster": RefreshPolicy("nba_stats", 86400),
    "get_team_metadata": RefreshPolicy("nba_stats", 30 * 86400),
    "get_financial_ledger": RefreshPolicy("finance", 86400),
    "get_scoreboard": RefreshPolicy("schedule", 30, 100, fallback="get_scoreboard_fallback"),
    "get_game_box_score": RefreshPolicy("nba_web", 60, 90, fallback="get_game_box_score_fallback"),
}
for _operation in ("get_seasons_list", "get_season_detail", "get_playoffs_summary", "get_historical_all_nba",
                   "get_all_star_game_summary", "get_all_rookie_team", "get_all_defensive_team", "get_draft_history"):
    POLICIES[_operation] = RefreshPolicy("archive", 0)
for _operation in ("get_player_game_batch", "get_current_season_stats", "get_game_log", "get_team_stats",
                   "get_standings", "get_league_team_ratings", "get_league_leaders", "get_active_player_stats",
                   "get_active_player_advanced", "get_advanced_stats"):
    POLICIES[_operation] = RefreshPolicy("nba_stats", 86400, 20,
        attempts=8 if _operation == "get_league_leaders" else 3)
for _operation in ("get_scoreboard_fallback", "get_game_box_score_fallback"):
    POLICIES[_operation] = RefreshPolicy("nba_stats", 60, 90)

POLICIES["get_standings"] = RefreshPolicy("nba_stats", 7200, 20)


def refresh_policy(operation: str) -> RefreshPolicy:
    try:
        return POLICIES[operation]
    except KeyError as exc:
        raise ValueError("operation has no refresh policy") from exc
