"""Data Transfer Objects (DTO) and schemas for NBA player statistics."""
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class PlayerBioDTO(BaseModel):
    """Biographical information and physical attributes of an NBA player."""
    model_config = ConfigDict(frozen=True)

    player_id: int = Field(..., description="NBA Person ID")
    name: str = Field(..., description="Full display name")
    position: str = Field(default="N/A", description="Primary playing position")
    jersey_number: str = Field(default="N/A", description="Jersey number")
    team_name: str = Field(default="Free Agent / Retired", description="Team name")
    height: str = Field(default="N/A", description="Height in metric and imperial format")
    weight: str = Field(default="N/A", description="Weight in metric and imperial format")
    draft: str = Field(default="Undrafted", description="Draft year, round, and pick")
    college_or_country: str = Field(default="N/A", description="College or origin country")
    is_active: bool = Field(default=False, description="Whether player is currently active")
    photo_url: str = Field(..., description="Official NBA CDN headshot image URL")

    @property
    def full_name(self) -> str:
        """Alias for name for cross-compatibility across services."""
        return self.name


class PlayerSeasonStatsDTO(BaseModel):
    """Statistics for a single regular season."""
    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="Season label (e.g. 2024-25)")

    @property
    def season_id(self) -> str:
        """Alias for season for cross-compatibility."""
        return self.season
    team_abbreviation: str = Field(default="TOT", description="Team abbreviation")
    gp: int = Field(default=0, description="Games played")
    min_per_game: float = Field(default=0.0, description="Minutes per game")
    pts_per_game: float = Field(default=0.0, description="Points per game")
    reb_per_game: float = Field(default=0.0, description="Rebounds per game")
    ast_per_game: float = Field(default=0.0, description="Assists per game")
    stl_per_game: float = Field(default=0.0, description="Steals per game")
    blk_per_game: float = Field(default=0.0, description="Blocks per game")
    tov_per_game: float = Field(default=0.0, description="Turnovers per game")
    fg_pct: float = Field(default=0.0, description="Field goal percentage (0.0 - 1.0)")
    fg3_pct: float = Field(default=0.0, description="3-point field goal percentage (0.0 - 1.0)")
    ft_pct: float = Field(default=0.0, description="Free throw percentage (0.0 - 1.0)")


class PlayerSeasonSummaryDTO(BaseModel):
    """Compact summary of a season for list and pagination menus."""
    model_config = ConfigDict(frozen=True)

    season_id: str = Field(..., description="Season identifier (e.g. 2023-24)")
    team_abbreviation: str = Field(default="NBA", description="Team abbreviation")
    gp: int = Field(default=0, description="Games played")
    pts_per_game: float = Field(default=0.0, description="Points per game")
    reb_per_game: float = Field(default=0.0, description="Rebounds per game")
    ast_per_game: float = Field(default=0.0, description="Assists per game")


class PlayerCareerStatsDTO(BaseModel):
    """Aggregated career statistics (both totals and per-game averages)."""
    model_config = ConfigDict(frozen=True)

    gp_total: int = Field(default=0, description="Total career games played")
    min_total: float = Field(default=0.0, description="Total minutes played")
    pts_total: float = Field(default=0.0, description="Total points scored")
    reb_total: float = Field(default=0.0, description="Total rebounds")
    ast_total: float = Field(default=0.0, description="Total assists")
    stl_total: float = Field(default=0.0, description="Total steals")
    blk_total: float = Field(default=0.0, description="Total blocks")
    fg_pct: float = Field(default=0.0, description="Career field goal percentage")
    fg3_pct: float = Field(default=0.0, description="Career 3-point percentage")
    ft_pct: float = Field(default=0.0, description="Career free throw percentage")

    pts_per_game: float = Field(default=0.0, description="Career points per game")
    reb_per_game: float = Field(default=0.0, description="Career rebounds per game")
    ast_per_game: float = Field(default=0.0, description="Career assists per game")
    stl_per_game: float = Field(default=0.0, description="Career steals per game")
    blk_per_game: float = Field(default=0.0, description="Career blocks per game")
    min_per_game: float = Field(default=0.0, description="Career minutes per game")


class GameLogEntryDTO(BaseModel):
    """Single game log boxscore entry with tournament context."""
    model_config = ConfigDict(frozen=True)

    game_date: str = Field(..., description="Formatted game date (e.g. Nov 15, 2024)")
    matchup: str = Field(..., description="Matchup details (e.g. LAL vs. GSW)")
    wl: str = Field(default="N/A", description="Result indicator and margin (e.g. W (+12))")
    min: int = Field(default=0, description="Minutes played")
    pts: int = Field(default=0, description="Points scored")
    reb: int = Field(default=0, description="Rebounds secured")
    ast: int = Field(default=0, description="Assists dished")
    stl: int = Field(default=0, description="Steals")
    blk: int = Field(default=0, description="Blocks")
    fg_pct: float = Field(default=0.0, description="Field goal percentage in game")
    season_type: str = Field(default="Regular Season", description="Regular Season | Playoffs | Play-In")
    game_badge: str = Field(default="🏀 РЕГ", description="🏀 РЕГ | 🏆 ПО | ⚡️ PLAY-IN")
    series_status: Optional[str] = Field(default=None, description="Playoff series status (e.g. Серия: 2-1)")


class PlayerAdvancedStatsDTO(BaseModel):
    """Advanced and deep analytical basketball metrics."""
    model_config = ConfigDict(frozen=True)

    ts_pct: float = Field(default=0.0, description="True Shooting Percentage (0.0 - 1.0)")
    efg_pct: float = Field(default=0.0, description="Effective Field Goal Percentage (0.0 - 1.0)")
    usg_pct: Optional[float] = Field(default=None, description="Usage Percentage estimate")
    pie_pct: Optional[float] = Field(default=None, description="Player Impact Estimate / Efficiency")
    off_rating: Optional[float] = Field(default=None, description="Offensive Rating")
    def_rating: Optional[float] = Field(default=None, description="Defensive Rating")
    net_rating: Optional[float] = Field(default=None, description="Net Rating")
    plus_minus_per_game: Optional[float] = Field(default=None, description="Average +/- per game")
    ast_to_tov: Optional[float] = Field(default=None, description="Assist to Turnover Ratio")

    # Sprint 5 Deep Advanced Profile
    pie: float = Field(default=0.0, description="Player Impact Estimate (PIE %)")
    true_usage: float = Field(default=0.0, description="True USG% taking TOV and AST into account")
    paint_pts_pct: float = Field(default=0.0, description="Share of points in the paint (% PTS Paint)")
    mid_range_pct: float = Field(default=0.0, description="Share of mid-range points (% PTS Mid-Range)")
    corner_3p_pct: float = Field(default=0.0, description="Corner 3-point percentage / efficiency")
    def_box_plus_minus: float = Field(default=0.0, description="Defensive Box Plus-Minus (DBPM)")
    on_court_diff: float = Field(default=0.0, description="On-Court Differential (with vs without player)")

