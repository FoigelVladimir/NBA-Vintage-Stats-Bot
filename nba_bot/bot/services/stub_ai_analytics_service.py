"""Stub implementation of BaseAIAnalyticsService acting as an extension point for future LLM inference."""
from typing import Optional

from bot.schemas.ml_features import AIAnalyticsPayloadDTO, PlayerFeatureVectorDTO
from bot.services.base_ai_analytics import BaseAIAnalyticsService
from bot.services.base_stats_provider import BaseStatsProvider
from bot.services.cache_service import CacheService
from bot.services.local_stats_provider import LocalStatsProvider
from bot.services.official_analytics_service import OfficialAnalyticsService
from bot.services.percentile_rating_service import PercentileRatingService


class StubAIAnalyticsService(BaseAIAnalyticsService):
    """Clean isolated extension point for future trained neural network / LLM inference."""

    def __init__(
        self,
        stats_provider: Optional[BaseStatsProvider] = None,
        official_service: Optional[OfficialAnalyticsService] = None,
        rating_service: Optional[PercentileRatingService] = None,
        cache_service: Optional[CacheService] = None,
    ) -> None:
        """Initialize stub AI service with official feature store engine and percentile rating service."""
        self.stats_provider = stats_provider or (
            official_service.stats_provider if official_service else LocalStatsProvider()
        )
        self.official_service = official_service or OfficialAnalyticsService(stats_provider=self.stats_provider)
        self.cache = cache_service or CacheService()
        self.rating_service = rating_service or PercentileRatingService(
            cache_service=self.cache,
            stats_provider=self.stats_provider,
        )

    async def extract_feature_vector(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> PlayerFeatureVectorDTO:
        """Delegate feature vector assembly to the official stats engine."""
        return await self.official_service.assemble_feature_vector(player_id, season)

    async def get_ai_insight(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> AIAnalyticsPayloadDTO:
        """Fetch AI insight with deterministic percentile rating and tactical summary."""
        season_label = season or "2024-25"
        cache_key = f"stats:player:{player_id}:ai_payload:{season_label}"
        cached = await self.cache.get(cache_key)
        if cached is not None and isinstance(cached, AIAnalyticsPayloadDTO):
            return cached

        # Calculate player rating via PercentileRatingService
        rating_dto = await self.rating_service.calculate_player_rating(
            player_id=player_id,
            season=season_label,
            stats_provider=self.stats_provider,
        )

        tactical_summary = (
            "Текстовый AI-скаутинг находится на этапе обучения нейросети (Этап 2). "
            "Числовой скоринг рассчитан на базе перцентилей лиги."
        )

        payload = AIAnalyticsPayloadDTO(
            player_id=player_id,
            season=season_label,
            is_ai_available=True,
            rating=rating_dto,
            ai_power_rating=rating_dto.overall if rating_dto else None,
            ai_tactical_summary=tactical_summary,
        )

        # Cache according to specification:
        # start_year < 2026: permanent cache (ttl=None)
        # active season (2026-27 or >= 2026): 12 hours (ttl=43200)
        start_year = 2024
        if "-" in season_label:
            try:
                start_year = int(season_label.split("-")[0])
            except ValueError:
                pass
        ttl = 43200 if (start_year >= 2026 or season_label == "2026-27") else None

        await self.cache.set(cache_key, payload, ttl=ttl)
        return payload
