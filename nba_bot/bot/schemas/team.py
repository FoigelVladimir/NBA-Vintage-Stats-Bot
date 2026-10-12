"""Data Transfer Objects (DTO) and schemas for Team entities."""
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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
    experience: str = Field(default="N/A", description="Years of NBA experience or 'R' for verified rookie")

    @property
    def jersey(self) -> str:
        """Alias for jersey_number."""
        return self.jersey_number


class TeamMetadataDTO(BaseModel):
    """Dated current classification, independent of regular-season results."""
    model_config = ConfigDict(frozen=True)
    team_id: int = Field(ge=1610612737, le=1610612766)
    conference: Literal["East", "West"]
    division: Literal["Atlantic", "Central", "Southeast", "Northwest", "Pacific", "Southwest"]

    @model_validator(mode="after")
    def validate_classification(self):
        east = {"Atlantic", "Central", "Southeast"}
        if (self.division in east) != (self.conference == "East"):
            raise ValueError("conference and division conflict")
        return self


class TeamRosterDTO(BaseModel):
    """Immutable DTO containing complete roster for an NBA team."""
    model_config = ConfigDict(frozen=True)

    team_id: int = Field(..., description="NBA Team ID")
    team_name: str = Field(..., description="Full team name")
    team_abbreviation: Optional[str] = Field(default=None, description="Team tri-code abbreviation")
    season: str = Field(..., description="Season label (e.g. 2024-25)")
    players: list[RosterPlayerDTO] = Field(default_factory=list, description="List of roster players")
    data_available: bool = Field(default=True, description="Whether the season roster was confirmed")
    source: Optional[Literal["nba_api", "local_snapshot"]] = None
    fetched_at: Optional[datetime] = None
    is_stale: bool = False


class TeamSeasonAppearanceDTO(BaseModel):
    """Confirmed games for one player with one team in one competition."""

    model_config = ConfigDict(frozen=True)

    season: str
    season_type: Literal["Regular Season", "Playoffs", "Preseason"]
    team_id: int = Field(description="NBA team ID or negative archive identity")
    team_name: str = Field(min_length=1)
    team_tri: str = Field(min_length=2)
    player_id: int = Field(description="Official NBA ID or negative source-qualified archive ID")
    player_name: str = Field(min_length=1)
    games_played: int = Field(gt=0)
    points: Optional[int] = Field(default=None, ge=0)
    fgm: Optional[int] = Field(default=None, ge=0)
    fga: Optional[int] = Field(default=None, ge=0)
    ftm: Optional[int] = Field(default=None, ge=0)
    fta: Optional[int] = Field(default=None, ge=0)
    source: str = Field(min_length=1)
    source_version: str = Field(min_length=1)
    fetched_at: datetime
    coverage_status: Literal["complete", "partial"]

    @model_validator(mode="after")
    def _validate_evidence(self) -> "TeamSeasonAppearanceDTO":
        if self.team_id == 0:
            raise ValueError("team identity must be nonzero")
        if self.player_id == 0:
            raise ValueError("player identity must be nonzero")
        if self.team_tri.upper() == "TOT":
            raise ValueError("TOT is a total, not a team")
        if self.fgm is not None and self.fga is not None and self.fgm > self.fga:
            raise ValueError("FGM exceeds FGA")
        if self.ftm is not None and self.fta is not None and self.ftm > self.fta:
            raise ValueError("FTM exceeds FTA")
        if self.fetched_at.tzinfo is None:
            raise ValueError("fetched_at must include timezone")
        return self


class TeamRosterSnapshotDTO(BaseModel):
    """Observed roster membership at a known time, separate from games played."""

    model_config = ConfigDict(frozen=True)

    team_id: int = Field(gt=0)
    team_name: str = Field(min_length=1)
    team_tri: str = Field(min_length=2)
    season: str
    season_type: Literal["Regular Season", "Playoffs", "Preseason"]
    as_of: datetime
    fetched_at: datetime
    source: str = Field(min_length=1)
    source_version: str = Field(min_length=1)
    coverage_status: Literal["complete", "partial", "confirmed_empty"]
    players: list[RosterPlayerDTO]

    @model_validator(mode="after")
    def _validate_evidence(self) -> "TeamRosterSnapshotDTO":
        if self.as_of.tzinfo is None or self.fetched_at.tzinfo is None:
            raise ValueError("snapshot dates must include timezone")
        if self.coverage_status == "confirmed_empty" and self.players:
            raise ValueError("confirmed empty snapshot has players")
        ids = [player.player_id for player in self.players]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate roster player")
        return self


class TeamStandingEntryDTO(BaseModel):
    """Immutable DTO representing a team's standing row in the conference table."""
    model_config = ConfigDict(frozen=True)

    team_id: int = Field(..., description="NBA Team ID")
    team_name: str = Field(..., description="Team name (e.g. Celtics)")
    abbreviation: str = Field(..., description="Team tri-code (e.g. BOS)")
    conference: str = Field(..., description="Conference (East / West)")
    division: Optional[str] = Field(default=None, description='Division supplied by the dated API response')
    rank: Optional[int] = Field(default=None, description="Playoff / conference rank (1-30)")
    wins: Optional[int] = Field(default=None, description="Total season wins")
    losses: Optional[int] = Field(default=None, description="Total season losses")
    win_pct: Optional[float] = Field(default=None, description="Win percentage (0.0 - 1.0)")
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
    central: list[TeamStandingEntryDTO] = Field(default_factory=list, description="Dated central group, only when the competition had three groups")
    results_available: bool = True
    unclassified: list[TeamStandingEntryDTO] = Field(default_factory=list, description="Teams without confirmed dated conference")
    season: str = Field(default="", description="Season label")
    fetched_at: Optional[datetime] = None
    snapshot_id: Optional[int] = None
    is_stale: bool = False


class TeamAdvancedStatsDTO(BaseModel):
    """Immutable DTO for advanced and baseline team metrics."""
    model_config = ConfigDict(frozen=True)

    team_id: int = Field(..., description="NBA Team ID")
    team_name: str = Field(..., description="Full team name")
    team_abbreviation: Optional[str] = Field(default=None, description="Team tri-code abbreviation")
    pace: Optional[float] = Field(default=None, description="Pace estimate (possessions per 48 min)")
    ortg: Optional[float] = Field(default=None, description="Offensive Rating (points scored per 100 poss)")
    drtg: Optional[float] = Field(default=None, description="Defensive Rating (points allowed per 100 poss)")
    net_rating: Optional[float] = Field(default=None, description="Net Rating (ORTG - DRTG)")
    pace_rank: Optional[int] = Field(default=None, description="League rank in Pace (1-30)")
    ortg_rank: Optional[int] = Field(default=None, description="League rank in Offensive Rating (1-30)")
    drtg_rank: Optional[int] = Field(default=None, description="League rank in Defensive Rating (1-30)")
    pts_per_game: Optional[float] = Field(default=None, description="Points scored per game")
    opp_pts_per_game: Optional[float] = Field(default=None, description="Points conceded per game")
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
        from bot.schemas.team_ids import TEAM_ID_TO_ABBR
        return TEAM_ID_TO_ABBR.get(self.team_id, "NBA")
