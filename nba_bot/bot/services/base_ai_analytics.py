"""Abstract interface for AI/ML analytics and player evaluation."""
from abc import ABC, abstractmethod
from typing import Optional

from bot.schemas.ml_features import MLInferenceResultDTO, PlayerFeatureVectorDTO


class BaseAIAnalyticsService(ABC):
    """Abstract interface for extracting player feature vectors and inferring Power/Impact ratings."""

    @abstractmethod
    async def extract_features(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> PlayerFeatureVectorDTO:
        """Extract and normalize raw basketball metrics into a structured Feature Vector.

        Args:
            player_id: NBA Person ID.
            season: Optional season label (e.g. '2023-24'). If omitted, current season is used.

        Returns:
            Immutable PlayerFeatureVectorDTO ready for ML inference or LLM context.
        """
        pass

    @abstractmethod
    async def calculate_power_rating(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> MLInferenceResultDTO:
        """Calculate composite player power rating and generate analytical verdict.

        In Sprint 4: Computed via heuristic baseline mathematical model.
        In Sprint 6: Drop-in replacement with trained neural network / LLM inference.

        Args:
            player_id: NBA Person ID.
            season: Optional season label.

        Returns:
            MLInferenceResultDTO with overall, offense, and defense ratings, archetype, and verdict.
        """
        pass
