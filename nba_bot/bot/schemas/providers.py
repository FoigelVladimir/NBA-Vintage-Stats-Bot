"""Structural read and refresh ports consumed by application screens."""

from typing import Optional, Protocol

from pydantic import JsonValue

from bot.schemas.archive import (
    AllDefensiveTeamDTO,
    AllNBATeamDTO,
    AllRookieTeamDTO,
    AllStarGameSummaryDTO,
    SeasonDraftDTO,
    SeasonPlayoffsSummaryDTO,
)
from bot.schemas.leaders import LeagueLeadersDTO
from bot.schemas.player import PlayerHeaderDTO
from bot.schemas.scoreboard import GameBoxScoreDTO, ScoreboardDTO
from bot.schemas.stats import (
    GameLogEntryDTO,
    PlayerAdvancedStatsDTO,
    PlayerBioDTO,
    PlayerCareerStatsDTO,
    PlayerSeasonStatsDTO,
    PlayerSeasonSummaryDTO,
)
from bot.schemas.team import (
    LeagueStandingsDTO,
    TeamAdvancedStatsDTO,
    TeamMetadataDTO,
    TeamRosterDTO,
)


class PlayerReader(Protocol):
    """Read contract for player screens."""

    async def get_career_metric_inputs(
        self, player_id: int
    ) -> Optional[PlayerSeasonStatsDTO]: ...

    async def get_player_bio(self, player_id: int) -> PlayerBioDTO: ...

    async def get_player_header(self, player_id: int) -> PlayerHeaderDTO: ...

    async def get_current_season_stats(
        self, player_id: int
    ) -> Optional[PlayerSeasonStatsDTO]: ...

    async def get_career_stats(
        self, player_id: int
    ) -> Optional[PlayerCareerStatsDTO]: ...

    async def get_seasons_list(
        self, player_id: int
    ) -> list[PlayerSeasonSummaryDTO]: ...

    async def get_season_detail(
        self, player_id: int, season_id: str
    ) -> Optional[PlayerSeasonStatsDTO]: ...

    async def get_game_log(
        self,
        player_id: int,
        limit: int = 5,
        season: Optional[str] = None,
        season_type: str = "Regular Season",
    ) -> list[GameLogEntryDTO]: ...

    async def get_advanced_stats(
        self, player_id: int, season: Optional[str] = None
    ) -> Optional[PlayerAdvancedStatsDTO]: ...


class TeamReader(Protocol):
    """Read contract for team screens."""

    async def get_team_metadata(self, team_id: int) -> TeamMetadataDTO: ...

    async def get_team_roster(
        self, team_id: int, season: Optional[str] = None
    ) -> Optional[TeamRosterDTO]: ...

    async def get_standings(
        self, season: Optional[str] = None
    ) -> Optional[LeagueStandingsDTO]: ...

    async def get_team_stats(
        self, team_id: int, season: Optional[str] = None
    ) -> Optional[TeamAdvancedStatsDTO]: ...

    async def get_league_team_ratings(
        self, season: Optional[str] = None, force_refresh: bool = False
    ) -> list[TeamAdvancedStatsDTO]: ...

    async def get_league_leaders(
        self, season: str | None = None
    ) -> LeagueLeadersDTO: ...


class ArchiveReader(Protocol):
    """Read contract for archive screens."""

    async def get_playoffs_summary(self, season: str) -> SeasonPlayoffsSummaryDTO: ...

    async def get_historical_all_nba(self, season: str) -> list[AllNBATeamDTO]: ...

    async def get_all_star_game_summary(self, season: str) -> AllStarGameSummaryDTO: ...

    async def get_all_rookie_team(self, season: str) -> Optional[AllRookieTeamDTO]: ...

    async def get_all_defensive_team(
        self, season: str
    ) -> Optional[AllDefensiveTeamDTO]: ...

    async def get_draft_history(self, season: str) -> Optional[SeasonDraftDTO]: ...


class MatchReader(Protocol):
    """Read contract for match screens."""

    async def get_game_date(self, game_id: str, fallback_date: str = "") -> str: ...

    async def get_scoreboard(
        self, game_date: Optional[str] = None
    ) -> ScoreboardDTO: ...

    async def get_game_box_score(
        self, game_id: str, *, snapshot_id: int | None = None
    ) -> GameBoxScoreDTO: ...


class RefreshCommands(Protocol):
    """Durable refresh commands; implementations must not fetch inside screens."""

    async def refresh(
        self,
        operation: str,
        arguments: dict[str, JsonValue],
        *,
        priority: int = 100,
        retry_failed: bool = True,
        respect_retry_at: bool = True,
    ) -> None: ...

    async def invalidate_scoreboard_cache(
        self, date_str: str | None = None
    ) -> None: ...


class ScreenStats(
    PlayerReader, TeamReader, ArchiveReader, MatchReader, RefreshCommands, Protocol
):
    """Combined compatibility facade; specialized ports remain separately usable."""

    async def get_league_leaders(
        self, season: str | None = None
    ) -> LeagueLeadersDTO: ...
