"""Stub implementation of BaseAIAnalyticsService acting as an extension point for future LLM inference."""
from typing import Optional

from bot.schemas.ml_features import AIAnalyticsPayloadDTO, PlayerFeatureVectorDTO
from bot.services.base_ai_analytics import BaseAIAnalyticsService
from bot.services.base_stats_provider import BaseStatsProvider
from bot.services.official_analytics_service import OfficialAnalyticsService


class StubAIAnalyticsService(BaseAIAnalyticsService):
    """Clean isolated extension point for future trained neural network / LLM inference."""

    def __init__(
        self,
        stats_provider: Optional[BaseStatsProvider] = None,
        official_service: Optional[OfficialAnalyticsService] = None,
    ) -> None:
        """Initialize stub AI service with official feature store engine."""
        self.official_service = official_service or OfficialAnalyticsService(stats_provider=stats_provider)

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
        """Return structured stub response indicating model training phase."""
        season_label = season or "2024-25"
        return AIAnalyticsPayloadDTO(
            player_id=player_id,
            season=season_label,
            is_ai_available=False,
            ai_power_rating=None,
        )
