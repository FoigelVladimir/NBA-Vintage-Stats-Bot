"""Data Transfer Objects for Historical NBA Archives, All-NBA teams, and All-Star games."""
from enum import Enum
from typing import Any, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, model_validator


class AllStarGameFormat(str, Enum):
    """Competition format of the NBA All-Star Game across different eras."""
    EAST_VS_WEST = "east_vs_west"
    CAPTAINS_DRAFT = "captains_draft"
    TOURNAMENT_4_TEAMS = "tournament_4_teams"
    TOURNAMENT_3_TEAMS = "tournament_3_teams"
    UNKNOWN = "unknown"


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
    elif asg_year == 2025:
        return AllStarGameFormat.TOURNAMENT_4_TEAMS
    elif asg_year == 2026:
        return AllStarGameFormat.TOURNAMENT_3_TEAMS
    elif asg_year > 2026:
        return AllStarGameFormat.UNKNOWN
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
    pts: Optional[int] = Field(default=None, description="Points scored")
    reb: Optional[int] = Field(default=None, description="Total rebounds")
    ast: Optional[int] = Field(default=None, description="Assists")
    stl: Optional[int] = Field(default=None, description="Steals")
    blk: Optional[int] = Field(default=None, description="Blocks")
    tov: Optional[int] = Field(default=None, description="Turnovers")
    fgm: Optional[int] = Field(default=None, description="Field goals made")
    fga: Optional[int] = Field(default=None, description="Field goals attempted")
    fg_pct: Optional[float] = Field(default=None, description="Field goal percentage")
    fg3m: Optional[int] = Field(default=None, description="3-pointers made")
    fg3a: Optional[int] = Field(default=None, description="3-pointers attempted")
    fg3_pct: Optional[float] = Field(default=None, description="3-point percentage")
    ftm: Optional[int] = Field(default=None, description="Free throws made")
    fta: Optional[int] = Field(default=None, description="Free throws attempted")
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
    injury_replacements: list[AllStarPlayerPerformanceDTO] = Field(default_factory=list, description="Injury replacements")
    selections: list[AllStarPlayerPerformanceDTO] = Field(default_factory=list, description="Selected players whose starter/reserve status is unknown")
    injury_notes: Optional[str] = Field(default=None, description="Injury notes for this conference / roster")

    @property
    def all_players(self) -> list[AllStarPlayerPerformanceDTO]:
        """Flattened list of all players (starters + reserves + injury_replacements)."""
        return self.starters + self.reserves + self.injury_replacements + self.selections

    def __len__(self) -> int:
        return len(self.all_players)

    def __iter__(self):
        return iter(self.all_players)

    def __getitem__(self, index):
        return self.all_players[index]


class AllStarGameSummaryDTO(BaseModel):
    """Summary of an NBA All-Star Game."""
    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="Season label (e.g. 1995-96)")
    team_1_name: str = Field(..., description="First team name (e.g. East or Team LeBron)")
    team_1_score: Optional[int] = Field(default=None, description="First team total score")
    team_2_name: str = Field(..., description="Second team name (e.g. West or Team Giannis)")
    team_2_score: Optional[int] = Field(default=None, description="Second team total score")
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
    injury_notes: Optional[str] = Field(default=None, description="General injury notes / replacements description")
    tournament_bracket: Optional[str] = Field(default=None, description="Bracket and games scores for tournament ASG formats")
    contest_winners: Optional[str] = Field(default=None, description="Saturday contest winners (3PT, Dunk, Skills, Rising Stars)")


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


class PlayoffGroupGameDTO(BaseModel):
    model_config = ConfigDict(frozen=True)
    group: str
    date: str
    team_1: str
    team_2: str
    score_1: Optional[int] = None
    score_2: Optional[int] = None
    status: str


class SeasonPlayoffsSummaryDTO(BaseModel):
    """Immutable summary of the NBA Playoffs for a specific season."""
    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="Season label (e.g. 1995-96)")
    champion: str = Field(..., description="NBA Champion name")
    finals_score: str = Field(..., description="NBA Finals score (e.g. 4-2)")
    series: list[PlayoffsSeriesEntryDTO] = Field(default_factory=list, description="List of playoff series entries")
    group_games: list[PlayoffGroupGameDTO] = Field(default_factory=list)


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
    all_star_mvp: Optional[str] = None
    mvp: Optional[str] = Field(default=None, description="Most Valuable Player (established 1955-56)")
    finals_mvp: Optional[str] = Field(default=None, description="Bill Russell Finals MVP (established 1968-69)")
    dpoy: Optional[str] = Field(default=None, description="Defensive Player of the Year (established 1982-83)")
    roty: Optional[str] = Field(default=None, description="Rookie of the Year (established 1952-53)")
    sixth_man: Optional[str] = Field(default=None, description="Sixth Man of the Year (established 1982-83)")
    mip: Optional[str] = Field(default=None, description="Most Improved Player (established 1985-86)")
    clutch_poy: Optional[str] = Field(default=None, description="Jerry West Clutch Player of the Year (established 2022-23)")
    scoring_ppg: Optional[float] = None
    scoring_leader: Optional[str] = Field(default=None, description="NBA Scoring Leader (since 1946-47)")
    coty: Optional[str] = Field(default=None, description="Coach of the Year (established 1962-63)")


class AllRookieTeamDTO(BaseModel):
    """Immutable representation of the NBA 1st All-Rookie Team."""
    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="Season label (e.g. 1995-96)")
    players: list[AllStarPlayerPerformanceDTO] = Field(default_factory=list, description="5 selected rookie players")
    second_team: list[AllStarPlayerPerformanceDTO] = Field(default_factory=list)


class AllDefensiveTeamDTO(BaseModel):
    """Immutable representation of the NBA All-Defensive 1st and 2nd Teams."""
    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="Season label (e.g. 1995-96)")
    first_team: list[AllStarPlayerPerformanceDTO] = Field(default_factory=list, description="5 players of 1st All-Defensive team")
    second_team: list[AllStarPlayerPerformanceDTO] = Field(default_factory=list, description="5 players of 2nd All-Defensive team")


class DraftPickDTO(BaseModel):
    """Immutable representation of an NBA Draft selection."""
    model_config = ConfigDict(frozen=True)

    overall_pick: Optional[int] = Field(default=None, description="Known overall pick number")
    round_pick: Optional[int] = Field(default=None, description="Confirmed selection number within the round")
    round_num: Optional[int] = Field(default=None, description="Known round number")
    team_id: Optional[int] = Field(default=None, description="NBA team ID when resolved")
    team_name: Optional[str] = Field(default=None, description="Drafting team when identified")
    team_tri: Optional[str] = Field(default=None, description="Known team tri-code")
    player_id: Optional[int] = Field(default=None, description="NBA Person ID when resolved")
    player_name: str = Field(..., description="Selected player's full name")
    organization: Optional[str] = Field(default=None, description="College, high school, or overseas club")
    source_league: Optional[str] = Field(default=None, description="NBA or BAA when known")


class SeasonDraftDTO(BaseModel):
    """Immutable collection of draft selections for a specific NBA season/year."""
    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="NBA season identifier (e.g. 2024-25)")
    draft_year: int = Field(..., description="Draft calendar year (e.g. 2024)")
    league: str = Field(default="NBA", description="Drafting league represented by the selections")
    picks: list[DraftPickDTO] = Field(default_factory=list, description="Ordered list of draft picks")

