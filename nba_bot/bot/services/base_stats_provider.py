"""Abstract interface defining the contract for sports statistics providers."""
from abc import ABC, abstractmethod
from typing import Optional

from bot.domain.errors import (
    StatsServiceUnavailableError as StatsServiceUnavailableError,
)
from bot.schemas.archive import (
    AllDefensiveTeamDTO,
    AllNBATeamDTO,
    AllRookieTeamDTO,
    AllStarGameSummaryDTO,
    SeasonDraftDTO,
    SeasonPlayoffsSummaryDTO,
)
from bot.schemas.scoreboard import GameBoxScoreDTO, ScoreboardDTO
from bot.schemas.player import PlayerHeaderDTO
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
    TeamRosterDTO,
)


class BaseStatsProvider(ABC):
    """Abstract base class establishing the async API contract for statistics providers (Adapter Pattern)."""

    async def refresh(self, operation: str, arguments: dict, *, priority: int = 50,
                      retry_failed: bool = False, respect_retry_at: bool = False) -> None:
        """Optional refresh command for offline implementations."""
        return None

    async def get_game_date(self, game_id: str, fallback_date: str = "") -> str:
        """Resolve a game date when a provider has no persisted date index."""
        return fallback_date

    async def invalidate_scoreboard_cache(self, date_str: str | None = None) -> None:
        """Optional durable refresh command for offline implementations."""
        return None

    async def get_team_metadata(self, team_id: int):
        """Metadata may be unavailable independently of other team statistics."""
        raise StatsServiceUnavailableError("Метаданные команды недоступны.")

    async def get_career_metric_inputs(self, player_id: int) -> Optional[PlayerSeasonStatsDTO]:
        """Optional attested counting inputs, independent of concrete providers."""
        return None

    async def get_player_header(self, player_id: int) -> PlayerHeaderDTO:
        """Compatibility path for providers without a compact local identity read."""
        bio = await self.get_player_bio(player_id)
        return PlayerHeaderDTO(**{field: getattr(bio, field)
                                 for field in PlayerHeaderDTO.model_fields})

    @abstractmethod
    async def get_player_bio(self, player_id: int) -> PlayerBioDTO:
        """Retrieve biographical and physical attributes for a player.

        Args:
            player_id: Unique NBA Person ID.

        Returns:
            PlayerBioDTO instance.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_current_season_stats(self, player_id: int) -> Optional[PlayerSeasonStatsDTO]:
        """Retrieve regular season statistics for the player's most recent active season.

        Args:
            player_id: Unique NBA Person ID.

        Returns:
            PlayerSeasonStatsDTO instance.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_career_stats(self, player_id: int) -> Optional[PlayerCareerStatsDTO]:
        """Retrieve aggregated career totals and per-game averages.

        Args:
            player_id: Unique NBA Person ID.

        Returns:
            PlayerCareerStatsDTO instance.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_seasons_list(self, player_id: int) -> list[PlayerSeasonSummaryDTO]:
        """Retrieve list of all distinct career seasons played by the athlete.

        Args:
            player_id: Unique NBA Person ID.

        Returns:
            List of PlayerSeasonSummaryDTO instances in chronological or reverse-chronological order.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_season_detail(self, player_id: int, season_id: str) -> Optional[PlayerSeasonStatsDTO]:
        """Retrieve granular per-game and shooting metrics for a specific historical season.

        Args:
            player_id: Unique NBA Person ID.
            season_id: Season label string (e.g. '2012-13', '1995-96').

        Returns:
            PlayerSeasonStatsDTO instance.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_game_log(
        self,
        player_id: int,
        limit: int = 5,
        season: Optional[str] = None,
        season_type: str = "Regular Season",
    ) -> list[GameLogEntryDTO]:
        """Retrieve box score entries for the player's most recent games.

        Args:
            player_id: Unique NBA Person ID.
            limit: Maximum count of recent games (default 5).
            season: Optional specific season label (e.g. '2023-24').
            season_type: Competition slice ('Regular Season' or 'Playoffs').

        Returns:
            List of GameLogEntryDTO items.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_advanced_stats(self, player_id: int, season: Optional[str] = None) -> Optional[PlayerAdvancedStatsDTO]:
        """Retrieve advanced analytical indicators including TS%, eFG%, Net Rating, and +/-.

        Args:
            player_id: Unique NBA Person ID.

        Returns:
            PlayerAdvancedStatsDTO instance.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_team_roster(self, team_id: int, season: Optional[str] = None) -> Optional[TeamRosterDTO]:
        """Retrieve active or historical roster of players for a specific NBA team.

        Args:
            team_id: Unique NBA Team ID.
            season: Optional season label (e.g. '1995-96', '2023-24'). If None, returns active season.

        Returns:
            TeamRosterDTO instance containing list of players with positions and jersey numbers.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_standings(self, season: Optional[str] = None) -> Optional[LeagueStandingsDTO]:
        """Retrieve league standings for Eastern and Western conferences for current or historical season.

        Args:
            season: Optional season label (e.g. '1995-96', '2023-24'). If omitted, current season is used.

        Returns:
            LeagueStandingsDTO instance with sorted team standings entries.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_playoffs_summary(self, season: str) -> SeasonPlayoffsSummaryDTO:
        """Retrieve playoffs summary and bracket series for a specific season.

        Args:
            season: Season label (e.g. '1995-96', '2023-24').

        Returns:
            SeasonPlayoffsSummaryDTO instance.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_team_stats(self, team_id: int, season: Optional[str] = None) -> Optional[TeamAdvancedStatsDTO]:
        """Retrieve advanced and baseline team metrics (Pace, ORTG, DRTG, Net Rating, ranks).

        Args:
            team_id: Unique NBA Team ID.
            season: Optional NBA season (defaults to active season).

        Returns:
            TeamAdvancedStatsDTO instance.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_league_team_ratings(
        self,
        season: Optional[str] = None,
        force_refresh: bool = False,
    ) -> list[TeamAdvancedStatsDTO]:
        """Retrieve league-wide team offensive and defensive ratings for all 30 NBA teams.

        Args:
            season: Optional NBA season (defaults to current season).
            force_refresh: If True, bypass cache and fetch directly from source.

        Returns:
            list[TeamAdvancedStatsDTO]: List of all 30 teams with ORTG, DRTG, ranks, etc.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    async def refresh_league_team_ratings(self, season: Optional[str] = None) -> list[TeamAdvancedStatsDTO]:
        """Force fetch fresh team estimated metrics, persist to SQLite, and update cache."""
        return await self.get_league_team_ratings(season=season, force_refresh=True)


    @abstractmethod
    async def get_historical_all_nba(self, season: str) -> list[AllNBATeamDTO]:
        """Retrieve All-NBA 1st, 2nd, and 3rd symbolic teams for a specific historical season.

        Args:
            season: Season label (e.g. '1995-96', '2023-24').

        Returns:
            List of AllNBATeamDTO instances.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_all_star_game_summary(self, season: str) -> AllStarGameSummaryDTO:
        """Retrieve All-Star Game boxscore summary, MVP, and rosters.

        Args:
            season: Season label (e.g. '1995-96', '2023-24').

        Returns:
            AllStarGameSummaryDTO instance.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    async def get_all_rookie_team(self, season: str) -> Optional[AllRookieTeamDTO]:
        """Retrieve All-Rookie 1st team for a specific season."""
        from bot.analytics.rules.all_rookie_history import get_all_rookie_team
        return get_all_rookie_team(season)

    async def get_all_defensive_team(self, season: str) -> Optional[AllDefensiveTeamDTO]:
        """Retrieve All-Defensive 1st and 2nd teams for a specific season."""
        from bot.analytics.rules.all_defensive_history import get_all_defensive_team
        return get_all_defensive_team(season)

    async def get_draft_history(self, season: str) -> Optional[SeasonDraftDTO]:
        """Retrieve historical NBA Draft selections for a specific season.

        Args:
            season: Season identifier (e.g. '2024-25', '1984-85').

        Returns:
            SeasonDraftDTO instance.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        from bot.analytics.rules.draft_history import get_historical_draft
        draft = get_historical_draft(season)
        if draft:
            return draft
        try:
            draft_year = int(season.split("-")[0]) if "-" in season else int(season[:4])
        except Exception:
            draft_year = 2024
        return SeasonDraftDTO(season=season, draft_year=draft_year, picks=[])


    @abstractmethod
    async def get_scoreboard(self, game_date: Optional[str] = None) -> ScoreboardDTO:
        """Retrieve daily games scoreboard, schedules, and live/final scores.

        Args:
            game_date: Optional date string in format 'YYYY-MM-DD'. If None, uses current date in US/Eastern.

        Returns:
            ScoreboardDTO instance.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass

    @abstractmethod
    async def get_game_box_score(self, game_id: str, *, snapshot_id: int | None = None) -> GameBoxScoreDTO:
        """Retrieve detailed traditional box score for a specific game.

        Args:
            game_id: NBA game identifier (e.g. '0022300001').

        Returns:
            GameBoxScoreDTO instance containing home and away team box scores.

        Raises:
            StatsServiceUnavailableError: On external network failure or rate limits.
        """
        pass
