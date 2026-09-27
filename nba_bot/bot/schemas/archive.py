"""Data Transfer Objects for Historical NBA Archives, All-NBA teams, and All-Star games."""
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class AllNBAPlayerDTO(BaseModel):
    """Immutable representation of a player selected to an All-NBA Team."""
    model_config = ConfigDict(frozen=True)

    player_id: int = Field(..., description="NBA Person ID")
    full_name: str = Field(..., description="Player full name")
    position: str = Field(..., description="Position: G (Guard), F (Forward), C (Center)")
    team_abbreviation: str = Field(..., description="Team tri-code (e.g. CHI, LAL)")


class AllNBATeamDTO(BaseModel):
    """Immutable representation of an All-NBA Team selection (1st, 2nd, or 3rd Team)."""
    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="Season label (e.g. 1995-96)")
    team_number: int = Field(..., description="Team number: 1, 2, or 3")
    players: list[AllNBAPlayerDTO] = Field(default_factory=list, description="List of 5 selected players")


class AllStarPlayerDTO(BaseModel):
    """Immutable representation of an All-Star participant."""
    model_config = ConfigDict(frozen=True)

    player_id: int = Field(..., description="NBA Person ID")
    full_name: str = Field(..., description="Player full name")
    team_name: str = Field(..., description="Conference or drafted team name")


class AllStarGameSummaryDTO(BaseModel):
    """Summary of an NBA All-Star Game."""
    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="Season label (e.g. 1995-96)")
    team_1_name: str = Field(..., description="First team name (e.g. East or Team LeBron)")
    team_1_score: int = Field(..., description="First team total score")
    team_2_name: str = Field(..., description="Second team name (e.g. West or Team Giannis)")
    team_2_score: int = Field(..., description="Second team total score")
    mvp_name: str = Field(..., description="All-Star Game MVP recipient name")
    mvp_player_id: Optional[int] = Field(default=None, description="Optional Person ID of the MVP")
    rosters: dict[str, list[AllStarPlayerDTO]] = Field(default_factory=dict, description="Rosters for both sides")


class SeasonArchiveDTO(BaseModel):
    """Immutable DTO for a historical NBA season."""
    model_config = ConfigDict(frozen=True, from_attributes=True)

    season_id: str = Field(..., description="Season label (e.g. 1995-96)")
    decade: str = Field(..., description="Decade label (e.g. 1990s)")
    champion_name: str = Field(..., description="Champion franchise name")
    champion_team_id: Optional[int] = Field(default=None, description="Champion team ID")
    runner_up_name: str = Field(..., description="Finalist / Runner-up franchise name")
    finals_score: str = Field(..., description="NBA Finals series score (e.g. 4-2)")
    finals_mvp: Optional[str] = Field(default=None, description="Finals MVP player name")
    season_mvp: Optional[str] = Field(default=None, description="Regular Season MVP player name")
    scoring_leader: Optional[str] = Field(default=None, description="Regular season scoring champion")
