"""Stub implementation of BaseAIAnalyticsService for research experimentation."""
from typing import Optional

from nba_model_lab.contracts import AIAnalyticsPayloadDTO, PlayerFeatureVectorDTO
from nba_model_lab.features import ModelFeatureExtractor
from nba_model_lab.ratings import PercentileRatingService, SimpleLabCache
from nba_model_lab.services.base import BaseAIAnalyticsService


class StubAIAnalyticsService(BaseAIAnalyticsService):
    """Isolated research extension point for player percentile ratings and mock LLM scouting."""

    def __init__(
        self,
        stats_provider: Optional[object] = None,
        official_service: Optional[object] = None,
        rating_service: Optional[PercentileRatingService] = None,
        cache_service: Optional[object] = None,
    ) -> None:
        self.stats_provider = stats_provider
        self.official_service = official_service
        self.cache = cache_service or SimpleLabCache()
        self.rating_service = rating_service or PercentileRatingService(
            cache_service=self.cache,
            stats_provider=self.stats_provider,
        )

    async def extract_feature_vector(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> PlayerFeatureVectorDTO:
        """Assemble feature vector using ModelFeatureExtractor."""
        season_label = season or "2024-25"
        bio = None
        stats = None
        if self.stats_provider and hasattr(self.stats_provider, "get_player_bio"):
            bio = await self.stats_provider.get_player_bio(player_id)
        if self.stats_provider and hasattr(self.stats_provider, "get_season_detail"):
            try:
                stats = await self.stats_provider.get_season_detail(player_id, season_label)
            except Exception:
                stats = None

        player_name = getattr(bio, "full_name", getattr(bio, "name", f"Player #{player_id}"))
        position = getattr(bio, "position", "N/A") or "N/A"

        return ModelFeatureExtractor.assemble_vector(
            player_id=player_id,
            player_name=player_name,
            season=season_label,
            position=position,
            season_stats=stats,
        )

    # Compatibility alias for lab testing
    async def get_player_features(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> PlayerFeatureVectorDTO:
        return await self.extract_feature_vector(player_id, season)

    async def get_ai_insight(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> AIAnalyticsPayloadDTO:
        """Fetch AI insight with deterministic percentile rating and tactical summary."""
        season_label = season or "2024-25"
        cache_key = f"lab:player:{player_id}:ai_payload:{season_label}"
        cached = await self.cache.get(cache_key)
        if cached is not None and isinstance(cached, AIAnalyticsPayloadDTO):
            return cached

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
            is_ai_available=False,
            rating=rating_dto,
            ai_power_rating=rating_dto.overall if rating_dto else None,
            ai_tactical_summary=tactical_summary,
        )

        await self.cache.set(cache_key, payload)
        return payload
