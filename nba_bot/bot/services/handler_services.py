"""Explicit per-application dependencies passed through aiogram handler data."""

from dataclasses import dataclass

from bot.schemas.providers import (
    ArchiveReader,
    MatchReader,
    PlayerReader,
    RefreshCommands,
    ScreenStats,
    TeamReader,
)
from bot.services.official_analytics_service import OfficialAnalyticsService
from bot.services.player_search import PlayerSearchService


@dataclass(frozen=True)
class HandlerServices:
    """Shared application services, with no construction during handler imports."""

    stats: ScreenStats
    analytics: OfficialAnalyticsService
    search: PlayerSearchService

    @property
    def players(self) -> PlayerReader:
        return self.stats

    @property
    def teams(self) -> TeamReader:
        return self.stats

    @property
    def archive(self) -> ArchiveReader:
        return self.stats

    @property
    def matches(self) -> MatchReader:
        return self.stats

    @property
    def refresh(self) -> RefreshCommands:
        return self.stats
