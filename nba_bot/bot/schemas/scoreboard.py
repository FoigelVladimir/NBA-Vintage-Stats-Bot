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
    nba_game_date: Optional[str] = None  # Explicit ET calendar date "YYYY-MM-DD"
    display_date_msk: Optional[str] = None  # Moscow formatted date (e.g. "04.10" or "03.10 (ночь на 04.10)")
    games: list[GameScoreEntryDTO] = Field(default_factory=list)
    total_games: int = 0

    @model_validator(mode="before")
    @classmethod
    def populate_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "total_games" not in data or data.get("total_games") == 0:
                games = data.get("games", [])
                if isinstance(games, list):
                    data["total_games"] = len(games)
            if not data.get("nba_game_date") and data.get("date_str"):
                data["nba_game_date"] = data["date_str"]
        return data


class BoxScorePlayerItemDTO(BaseModel):
    """Individual player statistical record in a traditional game box score."""
    model_config = ConfigDict(frozen=True)

    player_id: int
    player_name: str
    jersey_number: str = ""
    position: str = ""
    minutes: str = "0:00"  # Format: "34:12", "12", "DNP"
    pts: int = 0
    reb: int = 0
    ast: int = 0
    stl: int = 0
    blk: int = 0
    fg_pct: Optional[float] = None
    plus_minus: Optional[int] = None
    is_starter: bool = False
    is_dnp: bool = False


class TeamBoxScoreDTO(BaseModel):
    """Single team comprehensive box score with starters and bench split."""
    model_config = ConfigDict(frozen=True)

    game_id: str
    team_id: int
    team_name: str
    team_tri: str
    is_home: bool
    total_score: int
    starters: list[BoxScorePlayerItemDTO] = Field(default_factory=list)
    bench: list[BoxScorePlayerItemDTO] = Field(default_factory=list)
    all_players: list[BoxScorePlayerItemDTO] = Field(default_factory=list)  # starters + bench

    @model_validator(mode="before")
    @classmethod
    def populate_all_players(cls, data: Any) -> Any:
        if isinstance(data, dict):
            starters = data.get("starters") or []
            bench = data.get("bench") or []
            all_p = data.get("all_players")
            if not all_p and (starters or bench):
                data["all_players"] = list(starters) + list(bench)
            elif all_p and not starters and not bench:
                # If only all_players was provided, split into starters and bench
                data["starters"] = [p for p in all_p if getattr(p, "is_starter", False) or (isinstance(p, dict) and p.get("is_starter"))]
                data["bench"] = [p for p in all_p if not (getattr(p, "is_starter", False) or (isinstance(p, dict) and p.get("is_starter")))]
        return data


class GameBoxScoreDTO(BaseModel):
    """Complete game box score containing both home and away teams."""
    model_config = ConfigDict(frozen=True)

    game_id: str
    game_date: str
    status: str  # "scheduled" | "live" | "final"
    home_team: TeamBoxScoreDTO
    away_team: TeamBoxScoreDTO

