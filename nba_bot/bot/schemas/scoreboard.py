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
    home_periods: list[int] = Field(default_factory=list)
    away_periods: list[int] = Field(default_factory=list)
    home_ot: list[int] = Field(default_factory=list)
    away_ot: list[int] = Field(default_factory=list)
    score_fetched_at: Optional[datetime] = None
    score_is_stale: bool = False


class ScoreboardDTO(BaseModel):
    """Aggregate daily scoreboard holding all scheduled, live, and final matches."""
    model_config = ConfigDict(frozen=True)

    fetched_at: Optional[datetime] = None
    fresh_until: Optional[datetime] = None
    snapshot_id: Optional[int] = None
    is_stale: bool = False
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
    fgm: Optional[int] = Field(default=None, ge=0)
    fga: Optional[int] = Field(default=None, ge=0)
    fg3m: Optional[int] = Field(default=None, ge=0)
    fg3a: Optional[int] = Field(default=None, ge=0)
    ftm: Optional[int] = Field(default=None, ge=0)
    fta: Optional[int] = Field(default=None, ge=0)
    tov: Optional[int] = Field(default=None, ge=0)
    oreb: Optional[int] = Field(default=None, ge=0)
    dreb: Optional[int] = Field(default=None, ge=0)
    pf: Optional[int] = Field(default=None, ge=0)
    plus_minus: Optional[int] = None
    is_starter: bool = False
    is_dnp: bool = False


def _parse_boxscore_minutes_to_seconds(min_val: Any) -> int:
    """Parse minutes string ('34:12', '14:22', '12', 'DNP') to integer seconds for deterministic sorting."""
    if not min_val or str(min_val).strip().upper() == "DNP":
        return 0
    s = str(min_val).strip()
    if ":" in s:
        parts = s.split(":")
        try:
            return int(parts[0]) * 60 + int(parts[1])
        except (ValueError, IndexError):
            return 0
    try:
        return int(float(s) * 60)
    except (ValueError, TypeError):
        return 0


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
    periods: list[int] = Field(default_factory=list)
    ot: list[int] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def populate_all_players(cls, data: Any) -> Any:
        if isinstance(data, dict):
            starters = list(data.get("starters") or [])
            bench = list(data.get("bench") or [])
            all_p = data.get("all_players")

            def _get_bool(obj: Any, key: str) -> bool:
                if isinstance(obj, dict):
                    return bool(obj.get(key))
                return bool(getattr(obj, key, False))

            def _get_sec(obj: Any) -> int:
                min_val = obj.get("minutes") if isinstance(obj, dict) else getattr(obj, "minutes", "")
                return _parse_boxscore_minutes_to_seconds(min_val)

            def _get_pts(obj: Any) -> int:
                val = obj.get("pts") if isinstance(obj, dict) else getattr(obj, "pts", 0)
                try:
                    return int(val or 0)
                except (ValueError, TypeError):
                    return 0

            def _sort_rotation_key(p: Any):
                return (-_get_sec(p), -_get_pts(p))

            if not all_p and (starters or bench):
                rot_bench = [p for p in bench if not _get_bool(p, "is_dnp")]
                dnp_bench = [p for p in bench if _get_bool(p, "is_dnp")]
                rot_bench.sort(key=_sort_rotation_key)
                sorted_bench = rot_bench + dnp_bench
                data["bench"] = sorted_bench
                data["all_players"] = list(starters) + sorted_bench
            elif all_p and not starters and not bench:
                # If only all_players was provided, split into starters and bench
                starters_list = [p for p in all_p if _get_bool(p, "is_starter")]
                rot_bench = [p for p in all_p if not _get_bool(p, "is_starter") and not _get_bool(p, "is_dnp")]
                dnp_bench = [p for p in all_p if not _get_bool(p, "is_starter") and _get_bool(p, "is_dnp")]
                rot_bench.sort(key=_sort_rotation_key)
                sorted_bench = rot_bench + dnp_bench
                data["starters"] = starters_list
                data["bench"] = sorted_bench
                data["all_players"] = starters_list + sorted_bench
            elif all_p and (starters or bench):
                # Ensure all_players maintains: starters, active rotation, DNP tail
                starters_list = list(starters)
                rot_bench = [p for p in bench if not _get_bool(p, "is_dnp")]
                dnp_bench = [p for p in bench if _get_bool(p, "is_dnp")]
                rot_bench.sort(key=_sort_rotation_key)
                sorted_bench = rot_bench + dnp_bench
                data["bench"] = sorted_bench
                data["all_players"] = starters_list + sorted_bench
        return data


class GameBoxScoreDTO(BaseModel):
    """Complete game box score containing both home and away teams."""
    model_config = ConfigDict(frozen=True)

    game_id: str
    game_date: str
    status: str  # "scheduled" | "live" | "final"
    home_team: TeamBoxScoreDTO
    away_team: TeamBoxScoreDTO
    game_clock: Optional[str] = None
    fetched_at: Optional[datetime] = None
    snapshot_id: Optional[int] = None
    is_stale: bool = False

