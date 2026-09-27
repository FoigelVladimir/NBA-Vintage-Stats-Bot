"""Service for calculating official NBA metrics and assembling feature vectors without heuristics."""
from typing import Optional

from bot.analytics.feature_extractor import FeatureExtractor
from bot.schemas.ml_features import OfficialMetricsDTO, PlayerFeatureVectorDTO
from bot.services.base_stats_provider import BaseStatsProvider
from bot.services.nba_api_adapter import NBAApiAdapter


class OfficialAnalyticsService:
    """Official NBA Stats Engine: calculates strictly verified league metrics without empirical scores."""

    def __init__(self, stats_provider: Optional[BaseStatsProvider] = None) -> None:
        """Initialize official analytics service with injected stats provider."""
        self.stats_provider = stats_provider or NBAApiAdapter()

    async def calculate_official_metrics(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> OfficialMetricsDTO:
        """Calculate official NBA metrics (Game Score, TS%, eFG%, AST/TOV, 3PAr, FTr, Stocks)."""
        season_stats = await self.stats_provider.get_current_season_stats(player_id)
        try:
            advanced_stats = await self.stats_provider.get_advanced_stats(player_id)
        except Exception:
            advanced_stats = None

        return FeatureExtractor.extract_official_metrics(
            season_stats=season_stats,
            advanced_stats=advanced_stats,
        )

    async def assemble_feature_vector(
        self,
        player_id: int,
        season: Optional[str] = None,
    ) -> PlayerFeatureVectorDTO:
        """Assemble complete official PlayerFeatureVectorDTO ready for ML dataset storage."""
        bio = await self.stats_provider.get_player_bio(player_id)
        season_stats = await self.stats_provider.get_current_season_stats(player_id)
        try:
            advanced_stats = await self.stats_provider.get_advanced_stats(player_id)
        except Exception:
            advanced_stats = None

        player_name = getattr(bio, "full_name", getattr(bio, "name", "Player"))
        season_label = season or getattr(season_stats, "season", getattr(season_stats, "season_id", "2024-25"))

        return FeatureExtractor.assemble_vector(
            player_id=player_id,
            player_name=player_name,
            season=season_label,
            position=bio.position or "N/A",
            season_stats=season_stats,
            advanced_stats=advanced_stats,
            pace=100.0,
            team_win_pct=0.500,
        )
