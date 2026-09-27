"""Abstract contract for future AI/LLM player intelligence."""
from abc import ABC, abstractmethod
from typing import Optional

from bot.schemas.ml_features import AIAnalyticsPayloadDTO, PlayerFeatureVectorDTO


class BaseAIAnalyticsService(ABC):
    """Abstract interface establishing extension points for future neural network / LLM inference."""

    @abstractmethod
    async def extract_feature_vector(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> PlayerFeatureVectorDTO:
        """Extract and normalize raw basketball metrics into a structured official Feature Vector.

        Args:
            player_id: NBA Person ID.
            season: Optional season label (e.g. '2024-25'). If omitted, current season is used.

        Returns:
            Immutable PlayerFeatureVectorDTO ready for ML inference or LLM context.
        """
        pass

    @abstractmethod
    async def get_ai_insight(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> AIAnalyticsPayloadDTO:
        """Fetch AI insight or return pending notification payload when LLM is in training.

        Args:
            player_id: NBA Person ID.
            season: Optional season label.

        Returns:
            AIAnalyticsPayloadDTO with availability flag and structured status description.
        """
        pass

    # Backward compatibility alias
    async def extract_features(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> PlayerFeatureVectorDTO:
        """Alias for extract_feature_vector for backward compatibility."""
        return await self.extract_feature_vector(player_id, season)
