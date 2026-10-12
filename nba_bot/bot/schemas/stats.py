"""Data Transfer Objects (DTO) and schemas for NBA player statistics."""
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class PlayerBioDTO(BaseModel):
    """Biographical information and physical attributes of an NBA player."""
    model_config = ConfigDict(frozen=True)
    status_source: Optional[str] = None
    status_effective_at: Optional[str] = None
    nba_status: Optional[str] = None

    player_id: int = Field(..., description="NBA Person ID")
    name: str = Field(..., description="Full display name")
    position: str = Field(default="N/A", description="Primary playing position")
    jersey_number: str = Field(default="N/A", description="Jersey number")
    team_name: str = Field(default="Нет подтверждённой текущей команды", description="Team name")
    height: str = Field(default="N/A", description="Height in metric and imperial format")
    weight: str = Field(default="N/A", description="Weight in metric and imperial format")
    draft: str = Field(default="Нет данных", description="Draft year, round, and pick")
    college_or_country: str = Field(default="N/A", description="College or origin country")
    is_active: Optional[bool] = Field(default=None, description="Whether player is currently active")
    photo_url: str = Field(..., description="Official NBA CDN headshot image URL")

    @property
    def full_name(self) -> str:
        """Alias for name for cross-compatibility across services."""
        return self.name


class TeamSeasonSplitDTO(BaseModel):
    """Performance split for a player within a single team during a multi-team season."""
    model_config = ConfigDict(frozen=True)

    team_id: int = Field(..., description="NBA Team ID")
    team_abbreviation: str = Field(..., description="Team tri-code abbreviation")
    games_played: int = Field(default=0, description="Games played with this team")
    pts: float = Field(default=0.0, description="Points per game with this team")
    reb: Optional[float] = Field(default=None, description="Rebounds per game with this team")
    ast: float = Field(default=0.0, description="Assists per game with this team")
    plus_minus: Optional[float] = Field(default=None, description="Average +/- per game with this team")


class PlayerSeasonStatsDTO(BaseModel):
    """Statistics for a single regular season with era-aware nullable attributes."""
    model_config = ConfigDict(frozen=True)
    season_position: Optional[str] = None
    benchmarks: dict[str, dict[str, Optional[float]]] = Field(default_factory=dict)

    season: str = Field(..., description="Season label (e.g. 2024-25)")
    observed_games_only: bool = False
    available_fields: Optional[frozenset[str]] = Field(default=None, description="Observed per-game inputs when supplied by a source")

    @property
    def season_id(self) -> str:
        """Alias for season for cross-compatibility."""
        return self.season

    team_abbreviation: str = Field(default="TOT", description="Team abbreviation")
    gp: Optional[int] = Field(default=None, description="Games played")
    min_per_game: Optional[float] = Field(default=None, description="Minutes per game")
    pts_per_game: Optional[float] = Field(default=None, description="Points per game")
    reb_per_game: Optional[float] = Field(default=None, description="Rebounds per game")
    oreb_per_game: Optional[float] = Field(default=None, description="Offensive rebounds per game")
    dreb_per_game: Optional[float] = Field(default=None, description="Defensive rebounds per game")
    ast_per_game: Optional[float] = Field(default=None, description="Assists per game")
    stl_per_game: Optional[float] = Field(default=None, description="Steals per game")
    blk_per_game: Optional[float] = Field(default=None, description="Blocks per game")
    tov_per_game: Optional[float] = Field(default=None, description="Turnovers per game")
    pf_per_game: Optional[float] = Field(default=None, description="Personal fouls per game")
    fga_per_game: Optional[float] = Field(default=None, description="Field goals attempted per game")
    fgm_per_game: Optional[float] = Field(default=None, description="Field goals made per game")
    fta_per_game: Optional[float] = Field(default=None, description="Free throws attempted per game")
    ftm_per_game: Optional[float] = Field(default=None, description="Free throws made per game")
    fg_pct: Optional[float] = Field(default=None, description="Field goal percentage (0.0 - 1.0)")
    fg3m_per_game: Optional[float] = Field(default=None, description="3-pointers made per game")
    fg3a_per_game: Optional[float] = Field(default=None, description="3-pointers attempted per game")
    fg3_pct: Optional[float] = Field(default=None, description="3-point field goal percentage (0.0 - 1.0)")
    ft_pct: Optional[float] = Field(default=None, description="Free throw percentage (0.0 - 1.0)")
    plus_minus_per_game: Optional[float] = Field(default=None, description="Average +/- per game")
    ts_pct: Optional[float] = Field(default=None, description="True shooting percentage (0.0 - 1.0)")
    game_score: Optional[float] = Field(default=None, description="Hollinger Game Score per game")

    # Multi-team trade resolution fields
    is_traded: bool = Field(default=False, description="Whether player changed teams in this season")
    traded_teams: list[str] = Field(default_factory=list, description="Chronological list of team abbreviations")
    latest_team_id: Optional[int] = Field(default=None, description="Latest actual NBA team ID")
    splits: list[TeamSeasonSplitDTO] = Field(default_factory=list, description="Individual team stint splits")

    # Short aliases for cross-compatibility
    @property
    def min(self) -> Optional[float]:
        return self.min_per_game

    @property
    def reb(self) -> Optional[float]:
        return self.reb_per_game

    @property
    def ast(self) -> Optional[float]:
        return self.ast_per_game

    @property
    def stl(self) -> Optional[float]:
        return self.stl_per_game

    @property
    def blk(self) -> Optional[float]:
        return self.blk_per_game

    @property
    def tov(self) -> Optional[float]:
        return self.tov_per_game

    @property
    def pf(self) -> Optional[float]:
        return self.pf_per_game

    @property
    def fga(self) -> Optional[float]:
        return self.fga_per_game

    @property
    def fgm(self) -> Optional[float]:
        return self.fgm_per_game

    @property
    def fta(self) -> Optional[float]:
        return self.fta_per_game

    @property
    def ftm(self) -> Optional[float]:
        return self.ftm_per_game


class PlayerSeasonSummaryDTO(BaseModel):
    """Compact summary of a season for list and pagination menus."""
    model_config = ConfigDict(frozen=True)

    season_id: str = Field(..., description="Season identifier (e.g. 2023-24)")
    team_abbreviation: str = Field(default="NBA", description="Team abbreviation")
    gp: int = Field(default=0, description="Games played")
    pts_per_game: Optional[float] = Field(default=None, description="Points per game when available")
    reb_per_game: Optional[float] = Field(default=None, description="Rebounds per game when available")
    ast_per_game: Optional[float] = Field(default=None, description="Assists per game when available")
    is_traded: bool = Field(default=False, description="Whether player was traded in season")
    traded_teams: list[str] = Field(default_factory=list, description="List of traded teams")
    latest_team_id: Optional[int] = Field(default=None, description="Latest actual NBA team ID")


class PlayerCareerStatsDTO(BaseModel):
    """Aggregated career statistics (both totals and per-game averages)."""
    model_config = ConfigDict(frozen=True)
    no_regular_season_games: bool = False
    data_source: Optional[str] = None
    covered_seasons: tuple[str, ...] = ()
    complete_fields: Optional[frozenset[str]] = None
    coverage_note: Optional[str] = None
    no_games_evidence: Optional[str] = None

    gp_total: int = Field(default=0, description="Total career games played")
    min_total: Optional[float] = Field(default=None, description="Total minutes played, if known")
    pts_total: float = Field(default=0.0, description="Total points scored")
    reb_total: Optional[float] = Field(default=None, description="Total rebounds, if known")
    ast_total: Optional[float] = Field(default=None, description="Total assists")
    stl_total: Optional[float] = Field(default=None, description="Total steals, if known")
    blk_total: Optional[float] = Field(default=None, description="Total blocks, if known")
    fg_pct: Optional[float] = Field(default=None, description="Career field goal percentage")
    fg3_pct: Optional[float] = Field(default=None, description="Career 3-point percentage")
    ft_pct: Optional[float] = Field(default=None, description="Career free throw percentage")

    pts_per_game: float = Field(default=0.0, description="Career points per game")
    reb_per_game: Optional[float] = Field(default=None, description="Career rebounds per game, if known")
    ast_per_game: Optional[float] = Field(default=None, description="Career assists per game")
    stl_per_game: Optional[float] = Field(default=None, description="Career steals per game")
    blk_per_game: Optional[float] = Field(default=None, description="Career blocks per game")
    min_per_game: Optional[float] = Field(default=None, description="Career minutes per game")


class GameLogEntryDTO(BaseModel):
    """Single game log boxscore entry with tournament context."""
    model_config = ConfigDict(frozen=True)

    game_id: Optional[str] = Field(default=None, description="Unique NBA game id")
    game_date: str = Field(..., description="Formatted game date (e.g. Nov 15, 2024)")
    matchup: str = Field(..., description="Matchup details (e.g. LAL vs. GSW)")
    wl: str = Field(default="N/A", description="Result indicator and margin (e.g. W (+12))")
    min: Optional[int] = Field(default=None, description="Minutes played")
    pts: Optional[int] = Field(default=None, description="Points scored")
    reb: Optional[int] = Field(default=None, description="Rebounds secured")
    ast: Optional[int] = Field(default=None, description="Assists dished")
    stl: Optional[int] = Field(default=None, description="Steals")
    blk: Optional[int] = Field(default=None, description="Blocks")
    fg_pct: Optional[float] = Field(default=None, description="Field goal percentage in game")
    season_type: str = Field(default="Regular Season", description="Regular Season | Playoffs | Play-In | Pre Season")
    game_badge: str = Field(default="🏀 РЕГ", description="🏀 РЕГ | 🏆 ПО | ⚡️ PLAY-IN | ⚡️ PRE")
    series_status: Optional[str] = Field(default=None, description="Playoff series status (e.g. Серия: 2-1)")
    season_id: Optional[str] = Field(default=None, description="Season label (e.g. 2023-24)")


class PlayerAdvancedStatsDTO(BaseModel):
    """Advanced and deep analytical basketball metrics."""
    model_config = ConfigDict(frozen=True)
    season_position: Optional[str] = None
    benchmarks: dict[str, dict[str, Optional[float]]] = Field(default_factory=dict)
    impact_coverage_note: Optional[str] = None
    impact_complete: Optional[bool] = None
    archive_metrics: dict[str, float] = Field(default_factory=dict, description="Explicit period-specific Advanced archive fields, retaining source units")

    season: Optional[str] = Field(default=None, description="Period of the supplied metrics")
    ts_pct: Optional[float] = Field(default=None, description="True Shooting Percentage (0.0 - 1.0)")
    efg_pct: Optional[float] = Field(default=None, description="Effective Field Goal Percentage (0.0 - 1.0)")
    usg_pct: Optional[float] = Field(default=None, description="Confirmed usage share (0.0 - 1.0)")
    pie_pct: Optional[float] = Field(default=None, description="Player Impact Estimate / Efficiency")
    off_rating: Optional[float] = Field(default=None, description="Offensive Rating")
    def_rating: Optional[float] = Field(default=None, description="Defensive Rating")
    net_rating: Optional[float] = Field(default=None, description="Net Rating")
    plus_minus_per_game: Optional[float] = Field(default=None, description="Average +/- per game")
    ast_to_tov: Optional[float] = Field(default=None, description="Assist to Turnover Ratio")

    # Sprint 5 Deep Advanced Profile
    pie: Optional[float] = Field(default=None, description="Player Impact Estimate (PIE %)")
    true_usage: Optional[float] = Field(default=None, description="True USG% taking TOV and AST into account")
    paint_pts_pct: Optional[float] = Field(default=None, description="Share of points in the paint (% PTS Paint)")
    mid_range_pct: Optional[float] = Field(default=None, description="Share of mid-range points (% PTS Mid-Range)")
    corner_3p_pct: Optional[float] = Field(default=None, description="Corner 3-point percentage / efficiency")
    def_box_plus_minus: Optional[float] = Field(default=None, description="Defensive Box Plus-Minus (DBPM)")
    on_court_diff: Optional[float] = Field(default=None, description="On-Court Differential (with vs without player)")

    # Sprint 6.2 Impact & On/Off Metrics
    on_court_net_rating: Optional[float] = Field(default=None, description="Team Net Rating with player on court")
    off_court_net_rating: Optional[float] = Field(default=None, description="Team Net Rating with player off court")
    on_off_differential: Optional[float] = Field(default=None, description="On/Off Net Rating Differential (On - Off)")

