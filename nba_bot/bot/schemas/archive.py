"""Data Transfer Objects for Historical NBA Archives, All-NBA teams, and All-Star games."""
from enum import Enum
from typing import Any, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, model_validator


class AllStarGameFormat(str, Enum):
    """Competition format of the NBA All-Star Game across different eras."""
    EAST_VS_WEST = "east_vs_west"
    CAPTAINS_DRAFT = "captains_draft"
    TOURNAMENT_4_TEAMS = "tournament_4_teams"


def resolve_all_star_format(season: str) -> AllStarGameFormat:
    """Resolve the tournament format for a given NBA All-Star Game season.

    Args:
        season: Season identifier (e.g. '1995-96', '2019-20', '2023-24', '2024-25').

    Returns:
        AllStarGameFormat enum member.
    """
    clean = str(season).strip()
    if "-" in clean:
        parts = clean.split("-")
        if parts[0].isdigit():
            start_year = int(parts[0])
            asg_year = start_year + 1
        else:
            return AllStarGameFormat.EAST_VS_WEST
    elif clean.isdigit():
        asg_year = int(clean)
    else:
        return AllStarGameFormat.EAST_VS_WEST

    if 2018 <= asg_year <= 2023:
        return AllStarGameFormat.CAPTAINS_DRAFT
    elif asg_year >= 2025:
        return AllStarGameFormat.TOURNAMENT_4_TEAMS
    else:
        return AllStarGameFormat.EAST_VS_WEST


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


class AllStarPlayerPerformanceDTO(BaseModel):
    """Immutable representation of an All-Star participant's game performance / box score."""
    model_config = ConfigDict(frozen=True)

    player_id: int = Field(..., description="NBA Person ID")
    full_name: str = Field(..., description="Player full name")
    team_name: str = Field(..., description="Conference or drafted team name")
    team_abbreviation: Optional[str] = Field(default="", description="Team abbreviation (e.g. CHI, LAL)")
    position: Optional[str] = Field(default="", description="Player position (G, F, C, etc.)")
    pts: Optional[int] = Field(default=0, description="Points scored")
    reb: Optional[int] = Field(default=0, description="Total rebounds")
    ast: Optional[int] = Field(default=0, description="Assists")
    stl: Optional[int] = Field(default=0, description="Steals")
    blk: Optional[int] = Field(default=0, description="Blocks")
    tov: Optional[int] = Field(default=0, description="Turnovers")
    fgm: Optional[int] = Field(default=0, description="Field goals made")
    fga: Optional[int] = Field(default=0, description="Field goals attempted")
    fg_pct: Optional[float] = Field(default=None, description="Field goal percentage")
    fg3m: Optional[int] = Field(default=0, description="3-pointers made")
    fg3a: Optional[int] = Field(default=0, description="3-pointers attempted")
    fg3_pct: Optional[float] = Field(default=None, description="3-point percentage")
    ftm: Optional[int] = Field(default=0, description="Free throws made")
    fta: Optional[int] = Field(default=0, description="Free throws attempted")
    ft_pct: Optional[float] = Field(default=None, description="Free throw percentage")
    plus_minus: Optional[float] = Field(default=None, description="Plus/Minus")
    minutes: Optional[str] = Field(default=None, description="Minutes played")

    @property
    def points(self) -> Optional[int]:
        return self.pts

    @property
    def rebounds(self) -> Optional[int]:
        return self.reb

    @property
    def assists(self) -> Optional[int]:
        return self.ast

    @property
    def steals(self) -> Optional[int]:
        return self.stl

    @property
    def blocks(self) -> Optional[int]:
        return self.blk


class AllStarConferenceRosterDTO(BaseModel):
    """Immutable roster of an All-Star conference or captain squad with starters and reserves."""
    model_config = ConfigDict(frozen=True)

    conference: str = Field(default="", description="Conference or squad name (East, West, Team LeBron, etc.)")
    starters: list[AllStarPlayerPerformanceDTO] = Field(default_factory=list, description="Starting 5 players")
    reserves: list[AllStarPlayerPerformanceDTO] = Field(default_factory=list, description="Reserve players")

    @property
    def all_players(self) -> list[AllStarPlayerPerformanceDTO]:
        """Flattened list of all players (starters + reserves)."""
        return self.starters + self.reserves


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
    format_type: AllStarGameFormat = Field(
        default=AllStarGameFormat.EAST_VS_WEST,
        description="Competition format: east_vs_west, captains_draft, or tournament_4_teams"
    )
    status: str = Field(
        default="played",
        description="Game status: played, asg_not_established, asg_cancelled_lockout"
    )
    rosters: Optional[dict[str, Union[AllStarConferenceRosterDTO, list[AllStarPlayerDTO], list[AllStarPlayerPerformanceDTO]]]] = Field(
        default=None,
        description="Rosters for both sides (starters + reserves or player lists)"
    )
    box_score: list[AllStarPlayerPerformanceDTO] = Field(default_factory=list, description="Performance records for participants")


    @model_validator(mode="before")
    @classmethod
    def set_default_format_type(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "season" not in data and "season_id" in data:
                data["season"] = data["season_id"]
            if "format_type" not in data or data["format_type"] is None:
                season = data.get("season", "")
                data["format_type"] = resolve_all_star_format(season)
        return data

    @property
    def season_id(self) -> str:
        """Alias for season string."""
        return self.season


class PlayoffsSeriesEntryDTO(BaseModel):
    """Immutable representation of a single playoffs series result."""
    model_config = ConfigDict(frozen=True)

    round_name: str = Field(..., description="Round name (e.g. Finals, Conf Finals, Conf Semis, 1st Round)")
    team_1: str = Field(..., description="Team 1 name or tri-code")
    team_2: str = Field(..., description="Team 2 name or tri-code")
    score: str = Field(..., description="Series score (e.g. 4-2)")
    winner: str = Field(..., description="Winner name or tri-code")


class SeasonPlayoffsSummaryDTO(BaseModel):
    """Immutable summary of the NBA Playoffs for a specific season."""
    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="Season label (e.g. 1995-96)")
    champion: str = Field(..., description="NBA Champion name")
    finals_score: str = Field(..., description="NBA Finals score (e.g. 4-2)")
    series: list[PlayoffsSeriesEntryDTO] = Field(default_factory=list, description="List of playoff series entries")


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


class SeasonAwardsDTO(BaseModel):
    """Immutable representation of NBA official individual season awards according to era."""
    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="Season label (e.g. 1995-96)")
    mvp: Optional[str] = Field(default=None, description="Most Valuable Player (established 1955-56)")
    finals_mvp: Optional[str] = Field(default=None, description="Bill Russell Finals MVP (established 1968-69)")
    dpoy: Optional[str] = Field(default=None, description="Defensive Player of the Year (established 1982-83)")
    roty: Optional[str] = Field(default=None, description="Rookie of the Year (established 1952-53)")
    sixth_man: Optional[str] = Field(default=None, description="Sixth Man of the Year (established 1982-83)")
    mip: Optional[str] = Field(default=None, description="Most Improved Player (established 1985-86)")
    clutch_poy: Optional[str] = Field(default=None, description="Jerry West Clutch Player of the Year (established 2022-23)")
    scoring_leader: Optional[str] = Field(default=None, description="NBA Scoring Leader (since 1946-47)")
    coty: Optional[str] = Field(default=None, description="Coach of the Year (established 1962-63)")


class AllRookieTeamDTO(BaseModel):
    """Immutable representation of the NBA 1st All-Rookie Team."""
    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="Season label (e.g. 1995-96)")
    players: list[AllStarPlayerPerformanceDTO] = Field(default_factory=list, description="5 selected rookie players")


class AllDefensiveTeamDTO(BaseModel):
    """Immutable representation of the NBA All-Defensive 1st and 2nd Teams."""
    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="Season label (e.g. 1995-96)")
    first_team: list[AllStarPlayerPerformanceDTO] = Field(default_factory=list, description="5 players of 1st All-Defensive team")
    second_team: list[AllStarPlayerPerformanceDTO] = Field(default_factory=list, description="5 players of 2nd All-Defensive team")

