"""Service for calculating official NBA metrics and assembling feature vectors without heuristics."""
import asyncio
from typing import Optional

from bot.analytics.feature_extractor import FeatureExtractor
from bot.schemas.compare import HeadToHeadCompareDTO, PlayerCompareItemDTO
from bot.schemas.ml_features import (
    AIAnalyticsPayloadDTO,
    OfficialMetricsDTO,
    PlayerFeatureVectorDTO,
)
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

    async def build_compare_payload(
        self,
        player1_id: int,
        player2_id: int,
        season: Optional[str] = None,
    ) -> HeadToHeadCompareDTO:
        """Build Head-to-Head comparison payload between two NBA players."""
        async def _fetch_player_item(pid: int) -> PlayerCompareItemDTO:
            bio = await self.stats_provider.get_player_bio(pid)
            if season:
                try:
                    stats = await self.stats_provider.get_season_detail(pid, season)
                except Exception:
                    stats = await self.stats_provider.get_current_season_stats(pid)
            else:
                stats = await self.stats_provider.get_current_season_stats(pid)

            try:
                adv = await self.stats_provider.get_advanced_stats(pid)
            except Exception:
                adv = None

            metrics = FeatureExtractor.extract_official_metrics(
                season_stats=stats,
                advanced_stats=adv,
            )

            p_name = getattr(bio, "full_name", getattr(bio, "name", f"Player #{pid}"))
            return PlayerCompareItemDTO(
                player_id=pid,
                player_name=p_name,
                team_abbreviation=getattr(stats, "team_abbreviation", "TOT") or "TOT",
                position=getattr(bio, "position", "N/A") or "N/A",
                season=season or getattr(stats, "season", "2024-25"),
                pts=float(getattr(stats, "pts_per_game", 0.0)),
                reb=float(getattr(stats, "reb_per_game", 0.0)),
                ast=float(getattr(stats, "ast_per_game", 0.0)),
                stl=float(getattr(stats, "stl_per_game", 0.0)),
                blk=float(getattr(stats, "blk_per_game", 0.0)),
                tov=float(getattr(stats, "tov_per_game", 0.0)),
                fg_pct=float(getattr(stats, "fg_pct", 0.0)),
                fg3_pct=float(getattr(stats, "fg3_pct", 0.0)),
                ft_pct=float(getattr(stats, "ft_pct", 0.0)),
                official_metrics=metrics,
            )

        p1_item, p2_item = await asyncio.gather(
            _fetch_player_item(player1_id),
            _fetch_player_item(player2_id),
        )

        season_label = season or p1_item.season
        ai_verdict = AIAnalyticsPayloadDTO(
            player_id=player1_id,
            season=season_label,
            is_ai_available=False,
        )

        return HeadToHeadCompareDTO(
            player_1=p1_item,
            player_2=p2_item,
            llm_ai_verdict=ai_verdict,
        )
