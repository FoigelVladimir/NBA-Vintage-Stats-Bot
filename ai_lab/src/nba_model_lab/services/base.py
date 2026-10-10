"""Abstract contract for research AI/LLM player intelligence."""
from abc import ABC, abstractmethod
from typing import Optional

from nba_model_lab.contracts import AIAnalyticsPayloadDTO, PlayerFeatureVectorDTO


class BaseAIAnalyticsService(ABC):
    """Abstract interface establishing extension points for research model inference."""

    @abstractmethod
    async def extract_feature_vector(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> PlayerFeatureVectorDTO:
        """Extract and normalize basketball metrics into structured Feature Vector."""
        pass

    @abstractmethod
    async def get_ai_insight(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> AIAnalyticsPayloadDTO:
        """Fetch AI insight or return pending notification payload when model is in training."""
        pass
