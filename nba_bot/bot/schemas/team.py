"""Data Transfer Objects (DTO) and schemas for Team entities."""
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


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


class TeamRosterDTO(BaseModel):
    """Immutable DTO containing complete roster for an NBA team."""
    model_config = ConfigDict(frozen=True)

    team_id: int = Field(..., description="NBA Team ID")
    team_name: str = Field(..., description="Full team name")
    season: str = Field(..., description="Season label (e.g. 2024-25)")
    players: list[RosterPlayerDTO] = Field(default_factory=list, description="List of roster players")


class TeamStandingEntryDTO(BaseModel):
    """Immutable DTO representing a team's standing row in the conference table."""
    model_config = ConfigDict(frozen=True)

    team_id: int = Field(..., description="NBA Team ID")
    team_name: str = Field(..., description="Team name (e.g. Celtics)")
    abbreviation: str = Field(..., description="Team tri-code (e.g. BOS)")
    conference: str = Field(..., description="Conference (East / West)")
    rank: int = Field(..., description="Playoff / conference rank (1-15)")
    wins: int = Field(default=0, description="Total season wins")
    losses: int = Field(default=0, description="Total season losses")
    win_pct: float = Field(default=0.0, description="Win percentage (0.0 - 1.0)")
    games_back: float = Field(default=0.0, description="Games back from conference leader")
    streak: str = Field(default="N/A", description="Current winning/losing streak (e.g. W5, L2)")
    l10: str = Field(default="N/A", description="Record over last 10 games (e.g. 8-2)")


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
    pace: float = Field(default=0.0, description="Pace estimate (possessions per 48 min)")
    ortg: float = Field(default=0.0, description="Offensive Rating (points scored per 100 poss)")
    drtg: float = Field(default=0.0, description="Defensive Rating (points allowed per 100 poss)")
    net_rating: float = Field(default=0.0, description="Net Rating (ORTG - DRTG)")
    pace_rank: Optional[int] = Field(default=None, description="League rank in Pace (1-30)")
    ortg_rank: Optional[int] = Field(default=None, description="League rank in Offensive Rating (1-30)")
    drtg_rank: Optional[int] = Field(default=None, description="League rank in Defensive Rating (1-30)")
    pts_per_game: float = Field(default=0.0, description="Points scored per game")
    opp_pts_per_game: float = Field(default=0.0, description="Points conceded per game")
