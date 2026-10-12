"""Shared live budgets; polling, freshness and queue routing use one policy."""
from dataclasses import dataclass
from datetime import datetime, timedelta

CDN_OPERATIONS = frozenset({"get_scoreboard", "get_game_box_score"})
FALLBACK_OPERATIONS = frozenset(operation + "_fallback" for operation in CDN_OPERATIONS)

PREGAME_LEAD = timedelta(minutes=3)
FINAL_CONFIRMATION_WINDOW = timedelta(minutes=3)
TIPOFF_GRACE = timedelta(hours=8)


def tipoff_window_open(start: datetime | None, now: datetime) -> bool:
    """Unknown schedules are discovered through the board, not game-page polling."""
    return start is not None and now - TIPOFF_GRACE <= start <= now + PREGAME_LEAD


@dataclass(frozen=True)
class LivePollingPolicy:
    scoreboard_seconds: int = 30
    boxscore_seconds: int = 60

    def __post_init__(self) -> None:
        if not all(type(value) is int and 5 <= value <= 60 for value in (
            self.scoreboard_seconds, self.boxscore_seconds
        )):
            raise ValueError("live intervals must be between 5 and 60 seconds")


def configured_live_policy() -> LivePollingPolicy:
    from bot.config import config

    return LivePollingPolicy(config.live_scoreboard_seconds, config.live_boxscore_seconds)
