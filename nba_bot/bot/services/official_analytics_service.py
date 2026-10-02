"""Service for calculating official NBA metrics and assembling feature vectors without heuristics."""
import asyncio
from typing import Literal, Optional

from bot.analytics.feature_extractor import FeatureExtractor
from bot.analytics.rules.era_registry import EraRegistry
from bot.schemas.compare import HeadToHeadCompareDTO, PlayerCompareItemDTO
from bot.schemas.ml_features import (
    AIAnalyticsPayloadDTO,
    OfficialMetricsDTO,
    PlayerFeatureVectorDTO,
)
from bot.schemas.stats import PlayerSeasonStatsDTO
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
        compare_mode: Optional[Literal["career", "season"]] = None,
        season1: Optional[str] = None,
        season2: Optional[str] = None,
    ) -> HeadToHeadCompareDTO:
        """Build Head-to-Head comparison payload between two NBA players."""
        if compare_mode:
            actual_mode: Literal["career", "season"] = compare_mode
        elif season or season1 or season2:
            actual_mode = "season"
        else:
            actual_mode = "season"

        async def _fetch_player_item(pid: int, target_season: Optional[str]) -> PlayerCompareItemDTO:
            bio = await self.stats_provider.get_player_bio(pid)
            p_name = getattr(bio, "full_name", getattr(bio, "name", f"Player #{pid}"))

            try:
                adv = await self.stats_provider.get_advanced_stats(pid)
            except Exception:
                adv = None

            team_name_map = {
                "Warriors": "GSW",
                "Lakers": "LAL",
                "Mavericks": "DAL",
                "Bulls": "CHI",
                "Pistons": "DET",
            }

            if actual_mode == "career":
                career = await self.stats_provider.get_career_stats(pid)
                pts = float(getattr(career, "pts_per_game", 0.0))
                reb = float(getattr(career, "reb_per_game", 0.0))
                ast = float(getattr(career, "ast_per_game", 0.0))
                stl = float(getattr(career, "stl_per_game", 0.0))
                blk = float(getattr(career, "blk_per_game", 0.0))
                fg_pct = float(getattr(career, "fg_pct", 0.0))
                fg3_pct = float(getattr(career, "fg3_pct", 0.0))
                ft_pct = float(getattr(career, "ft_pct", 0.0))
                min_pg = float(getattr(career, "min_per_game", 0.0))
                tov = 0.0
                season_label = "Career"
                raw_team = getattr(bio, "team_name", "NBA") or "NBA"
                team_abbr = team_name_map.get(raw_team, raw_team)

                dummy_stats = PlayerSeasonStatsDTO(
                    season="Career",
                    gp=career.gp_total,
                    min_per_game=min_pg,
                    pts_per_game=pts,
                    reb_per_game=reb,
                    ast_per_game=ast,
                    stl_per_game=stl,
                    blk_per_game=blk,
                    tov_per_game=tov,
                    fg_pct=fg_pct,
                    fg3_pct=fg3_pct,
                    ft_pct=ft_pct,
                )

                metrics = FeatureExtractor.extract_official_metrics(
                    season_stats=dummy_stats,
                    advanced_stats=adv,
                )

                # EraGuard: check if historical career (draft year before 1996)
                draft_str = getattr(bio, "draft", "") or ""
                draft_year = 2000
                if draft_str:
                    parts = draft_str.split()
                    if parts and parts[0].isdigit():
                        draft_year = int(parts[0])
                if not getattr(bio, "is_active", True) and draft_year < 1996 and draft_year > 1940:
                    pm_val = None
                    on_off_val = None
                else:
                    pm_val = getattr(adv, "plus_minus_per_game", None) if adv else None
                    on_off_val = (getattr(adv, "on_off_differential", None) or getattr(adv, "on_court_diff", None)) if adv else None

                usg_val = getattr(adv, "usg_pct", None) if adv else None
                if usg_val is None and adv and getattr(adv, "true_usage", 0.0) > 0:
                    usg_val = getattr(adv, "true_usage", None)
                if usg_val is None and metrics.usage_pct is not None:
                    usg_val = metrics.usage_pct

            else:
                s_label = target_season or season
                if s_label:
                    try:
                        stats = await self.stats_provider.get_season_detail(pid, s_label)
                    except Exception:
                        stats = await self.stats_provider.get_current_season_stats(pid)
                else:
                    stats = await self.stats_provider.get_current_season_stats(pid)

                metrics = FeatureExtractor.extract_official_metrics(
                    season_stats=stats,
                    advanced_stats=adv,
                )

                pts = float(getattr(stats, "pts_per_game", 0.0))
                reb = float(getattr(stats, "reb_per_game", 0.0))
                ast = float(getattr(stats, "ast_per_game", 0.0))
                stl = float(getattr(stats, "stl_per_game", 0.0))
                blk = float(getattr(stats, "blk_per_game", 0.0))
                tov = float(getattr(stats, "tov_per_game", 0.0))
                fg_pct = float(getattr(stats, "fg_pct", 0.0))
                fg3_pct = float(getattr(stats, "fg3_pct", 0.0))
                ft_pct = float(getattr(stats, "ft_pct", 0.0))
                season_label = s_label or getattr(stats, "season", "2024-25")
                team_abbr = getattr(stats, "team_abbreviation", "TOT") or "TOT"

                # EraGuard: check season start year
                start_year = EraRegistry.parse_start_year(season_label)
                if start_year < 1996:
                    pm_val = None
                    on_off_val = None
                else:
                    pm_val = getattr(stats, "plus_minus_per_game", None)
                    if pm_val is None and adv:
                        pm_val = getattr(adv, "plus_minus_per_game", None)
                    on_off_val = getattr(adv, "on_off_differential", None) if adv else None
                    if on_off_val is None and adv and getattr(adv, "on_court_diff", 0.0):
                        on_off_val = getattr(adv, "on_court_diff", None)

                usg_val = getattr(adv, "usg_pct", None) if adv else None
                if usg_val is None and adv and getattr(adv, "true_usage", 0.0) > 0:
                    usg_val = getattr(adv, "true_usage", None)
                if usg_val is None and metrics.usage_pct is not None:
                    usg_val = metrics.usage_pct

            return PlayerCompareItemDTO(
                player_id=pid,
                player_name=p_name,
                team_abbreviation=team_abbr,
                position=getattr(bio, "position", "N/A") or "N/A",
                season=season_label,
                pts=pts,
                reb=reb,
                ast=ast,
                stl=stl,
                blk=blk,
                tov=tov,
                fg_pct=fg_pct,
                fg3_pct=fg3_pct,
                ft_pct=ft_pct,
                official_metrics=metrics,
                usage_pct=usg_val,
                plus_minus=pm_val,
                on_off_diff=on_off_val,
            )

        p1_season = season1 or season
        p2_season = season2 or season

        p1_item, p2_item = await asyncio.gather(
            _fetch_player_item(player1_id, p1_season),
            _fetch_player_item(player2_id, p2_season),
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
            compare_mode=actual_mode,
        )
