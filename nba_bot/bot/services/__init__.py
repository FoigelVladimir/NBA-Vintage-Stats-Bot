"""Services package exposing business logic, search, caching, and stats adapters."""
from bot.services.base_ai_analytics import BaseAIAnalyticsService
from bot.services.base_stats_provider import BaseStatsProvider, StatsServiceUnavailableError
from bot.services.cache_service import CacheService
from bot.services.nba_api_adapter import NBAApiAdapter
from bot.services.official_analytics_service import OfficialAnalyticsService
from bot.services.percentile_rating_service import PercentileRatingService
from bot.services.player_search import PlayerSearchService
from bot.services.stub_ai_analytics_service import StubAIAnalyticsService

__all__ = [
    "BaseStatsProvider",
    "StatsServiceUnavailableError",
    "CacheService",
    "NBAApiAdapter",
    "PlayerSearchService",
    "OfficialAnalyticsService",
    "BaseAIAnalyticsService",
    "StubAIAnalyticsService",
    "PercentileRatingService",
]
