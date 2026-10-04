"""Data Transfer Objects (DTO) and schemas for Team entities."""
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class TeamSchema(BaseModel):
    """Schema representing an NBA team from local repository."""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="NBA Team ID")
    full_name: str = Field(..., description="Full team name (e.g. Los Angeles Lakers)")
    abbreviation: str = Field(..., description="Tri-code abbreviation (e.g. LAL)")
    conference: str = Field(..., description="NBA Conference (East / West)")
    division: str = Field(..., description="NBA Division name")


class RosterPlayerDTO(BaseModel):
    """Immutable DTO for a player in a team's active roster."""
    model_config = ConfigDict(frozen=True)

    player_id: int = Field(..., description="NBA Person ID")
    full_name: str = Field(..., description="Full player name")
    jersey_number: str = Field(default="N/A", description="Jersey number")
    position: str = Field(default="N/A", description="Primary playing position")
    height: str = Field(default="N/A", description="Player height (metric and imperial)")
    weight: str = Field(default="N/A", description="Player weight (metric and imperial)")
    experience: str = Field(default="R", description="Years of NBA experience or 'R' for rookie")

    @property
    def jersey(self) -> str:
        """Alias for jersey_number."""
        return self.jersey_number


class TeamRosterDTO(BaseModel):
    """Immutable DTO containing complete roster for an NBA team."""
    model_config = ConfigDict(frozen=True)

    team_id: int = Field(..., description="NBA Team ID")
    team_name: str = Field(..., description="Full team name")
    team_abbreviation: Optional[str] = Field(default=None, description="Team tri-code abbreviation")
    season: str = Field(..., description="Season label (e.g. 2024-25)")
    players: list[RosterPlayerDTO] = Field(default_factory=list, description="List of roster players")


class TeamStandingEntryDTO(BaseModel):
    """Immutable DTO representing a team's standing row in the conference table."""
    model_config = ConfigDict(frozen=True)

    team_id: int = Field(..., description="NBA Team ID")
    team_name: str = Field(..., description="Team name (e.g. Celtics)")
    abbreviation: str = Field(..., description="Team tri-code (e.g. BOS)")
    conference: str = Field(..., description="Conference (East / West)")
    rank: Optional[int] = Field(default=1, description="Playoff / conference rank (1-30)")
    wins: Optional[int] = Field(default=0, description="Total season wins")
    losses: Optional[int] = Field(default=0, description="Total season losses")
    win_pct: Optional[float] = Field(default=0.0, description="Win percentage (0.0 - 1.0)")
    games_back: str = Field(default="-", description="Games back from conference leader (e.g. '-' or '2.5')")
    streak: str = Field(default="N/A", description="Current winning/losing streak (e.g. W5, L2)")
    l10: str = Field(default="N/A", description="Record over last 10 games (e.g. 8-2)")
    points_pg: Optional[float] = Field(default=None, description="Points scored per game")
    opp_points_pg: Optional[float] = Field(default=None, description="Points conceded per game")

    @field_validator("games_back", mode="before")
    @classmethod
    def _coerce_games_back(cls, v: Any) -> str:
        if v is None or v == 0 or v == 0.0 or str(v) in ("0", "0.0"):
            return "-"
        return str(v)


class LeagueStandingsDTO(BaseModel):
    """Immutable DTO containing East and West conference standings."""
    model_config = ConfigDict(frozen=True)

    east: list[TeamStandingEntryDTO] = Field(default_factory=list, description="Eastern conference standings")
    west: list[TeamStandingEntryDTO] = Field(default_factory=list, description="Western conference standings")
    season: str = Field(default="", description="Season label")


class TeamAdvancedStatsDTO(BaseModel):
    """Immutable DTO for advanced and baseline team metrics."""
    model_config = ConfigDict(frozen=True)

    team_id: int = Field(..., description="NBA Team ID")
    team_name: str = Field(..., description="Full team name")
    team_abbreviation: Optional[str] = Field(default=None, description="Team tri-code abbreviation")
    pace: Optional[float] = Field(default=0.0, description="Pace estimate (possessions per 48 min)")
    ortg: Optional[float] = Field(default=0.0, description="Offensive Rating (points scored per 100 poss)")
    drtg: Optional[float] = Field(default=0.0, description="Defensive Rating (points allowed per 100 poss)")
    net_rating: Optional[float] = Field(default=0.0, description="Net Rating (ORTG - DRTG)")
    pace_rank: Optional[int] = Field(default=15, description="League rank in Pace (1-30)")
    ortg_rank: Optional[int] = Field(default=15, description="League rank in Offensive Rating (1-30)")
    drtg_rank: Optional[int] = Field(default=15, description="League rank in Defensive Rating (1-30)")
    pts_per_game: Optional[float] = Field(default=0.0, description="Points scored per game")
    opp_pts_per_game: Optional[float] = Field(default=0.0, description="Points conceded per game")
    is_preseason_empty: bool = Field(default=False, description="True if season has 0 regular season games played (preseason)")
    season: str = Field(default="2026-27", description="Season identifier")

    @property
    def team_tri(self) -> str:
        """Helper property to get abbreviation / tri-code."""
        return self.team_abbreviation or self.abbreviation

    @property
    def is_preseason(self) -> bool:
        """Alias for is_preseason_empty flag."""
        return self.is_preseason_empty

    @property
    def abbreviation(self) -> str:
        """Helper property to get abbreviation or derive from team_name/id."""
        if self.team_abbreviation:
            return self.team_abbreviation
        from bot.services.nba_api_adapter import TEAM_ID_TO_ABBR
        return TEAM_ID_TO_ABBR.get(self.team_id, "NBA")
