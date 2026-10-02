"""Schemas and DTOs for NBA daily game schedule and live scoreboard."""
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


class GameStatus(str, Enum):
    """Lifecycle status of an NBA game."""
    SCHEDULED = "scheduled"
    LIVE = "live"
    FINAL = "final"


class GameScoreEntryDTO(BaseModel):
    """Snapshot representation of an individual game on the scoreboard."""
    model_config = ConfigDict(frozen=True)

    game_id: str
    home_team_id: int
    home_team_name: str
    home_team_tri: str
    home_score: Optional[int] = None
    away_team_id: int
    away_team_name: str
    away_team_tri: str
    away_score: Optional[int] = None
    status: GameStatus
    game_clock: Optional[str] = None
    start_time_utc: Optional[datetime] = None
    start_time_msk: Optional[str] = None
    series_note: Optional[str] = None
    arena: Optional[str] = None


class ScoreboardDTO(BaseModel):
    """Aggregate daily scoreboard holding all scheduled, live, and final matches."""
    model_config = ConfigDict(frozen=True)

    date_str: str  # Format: "YYYY-MM-DD"
    games: list[GameScoreEntryDTO] = Field(default_factory=list)
    total_games: int = 0

    @model_validator(mode="before")
    @classmethod
    def populate_total_games(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "total_games" not in data or data.get("total_games") == 0:
                games = data.get("games", [])
                if isinstance(games, list):
                    data["total_games"] = len(games)
        return data
