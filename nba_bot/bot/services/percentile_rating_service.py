"""Deterministic percentile rating service providing era-adjusted sports scale ratings (OVR 40–99)."""
from __future__ import annotations

import logging
import math
from typing import Any, Optional

from bot.analytics.rules.era_flags import EraRuleFlag
from bot.analytics.rules.era_registry import EraRegistry
from bot.analytics.rules.qualifier_rules import QualificationPolicy
from bot.database.repositories.league_context_repository import LeagueContextRepository
from bot.schemas.league_context import SeasonLeagueContextDTO
from bot.schemas.rating import PlayerRatingDTO, SubMetricsDTO
from bot.schemas.stats import PlayerBioDTO, PlayerSeasonStatsDTO
from bot.services.base_stats_provider import BaseStatsProvider
from bot.services.cache_service import CacheService

logger = logging.getLogger(__name__)


def norm_cdf(z: float) -> float:
    """Аналитическая аппроксимация стандартного нормального интеграла вероятности."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def calculate_submetric_score(z: float) -> int:
    """
    Универсальный перевод Z-score в шкалу 40-99 через перцентиль:
    - 50-й перцентиль (Z = 0.0, медиана лиги) -> 74-75
    - 84-й перцентиль (Z = +1.0, стартер выше среднего) -> 86
    - 97.7-й перцентиль (Z = +2.0, All-Star) -> 94
    - 99.5-й перцентиль (Z = +2.6, All-NBA 1st Team) -> 97
    - 99.9-й перцентиль (Z >= +3.1, исторический MVP сезон) -> 98-99
    """
    if math.isnan(z) or math.isinf(z):
        return 75
    percentile = norm_cdf(z)

    # Нелинейное степенное масштабирование диапазона [0.0, 1.0] -> [40, 99]
    if percentile >= 0.5:
        # Для верхней половины лиги: компрессия нижней границы и развертка элиты
        scaled = (percentile - 0.5) / 0.5  # 0.0 to 1.0
        score = 75.0 + 24.0 * (scaled ** 0.75)
    else:
        # Для нижней половины лиги
        scaled = (0.5 - percentile) / 0.5  # 0.0 to 1.0
        score = 75.0 - 35.0 * (scaled ** 0.85)

    return int(max(40, min(99, round(score))))


class PercentileRatingService:
    """Calculates deterministic era-adjusted percentile ratings for NBA players (Zero LLM / Zero Mock)."""

    norm_cdf = staticmethod(norm_cdf)
    calculate_submetric_score = staticmethod(calculate_submetric_score)
    calculate_sigmoid_score = staticmethod(calculate_submetric_score)

    def __init__(
        self,
        cache_service: Optional[CacheService] = None,
        context_repo: Optional[LeagueContextRepository] = None,
        stats_provider: Optional[BaseStatsProvider] = None,
    ) -> None:
        """Initialize PercentileRatingService with cache, optional repository, and stats provider.

        Args:
            cache_service: In-memory CacheService instance for caching evaluated ratings.
            context_repo: LeagueContextRepository instance for resolving historical benchmarks.
            stats_provider: BaseStatsProvider instance for fetching player bio/season stats.
        """
        self.cache = cache_service or CacheService()
        self.context_repo = context_repo
        self.stats_provider = stats_provider

    @staticmethod
    def calculate_z(val: Optional[float], mean: float, std: float) -> float:
        """Calculate direct standard score Z with zero-variance protection.

        Args:
            val: Observed metric value.
            mean: League benchmark mean.
            std: League benchmark standard deviation.

        Returns:
            Computed Z score, or 0.0 if variance is zero or val is None.
        """
        if val is None or math.isnan(val) or std == 0.0 or abs(std) < 1e-9:
            return 0.0
        return (val - mean) / std

    @staticmethod
    def calculate_inv_z(val: Optional[float], mean: float, std: float) -> float:
        """Calculate inverse standard score Z (lower is better, e.g. TOV, PF).

        Args:
            val: Observed metric value.
            mean: League benchmark mean.
            std: League benchmark standard deviation.

        Returns:
            Computed inverse Z score, or 0.0 if variance is zero or val is None.
        """
        if val is None or math.isnan(val) or std == 0.0 or abs(std) < 1e-9:
            return 0.0
        return (mean - val) / std

    @staticmethod
    def resolve_era_badge(season: str) -> str:
        """Determine era visual emoji badge based on historical start year.

        Args:
            season: Season label (e.g. '1995-96').

        Returns:
            '🏀 СОВРЕМ.' (1979+), '📼 КЛАССИКА' (1973–1979), or '📻 РЕТРО' (1946–1973).
        """
        year = EraRegistry.parse_start_year(season)
        if year >= 1979:
            return "🏀 СОВРЕМ."
        elif year >= 1973:
            return "📼 КЛАССИКА"
        return "📻 РЕТРО"

    @staticmethod
    def resolve_tier_label(overall: int) -> str:
        """Determine textual performance tier from overall rating.

        Args:
            overall: Overall rating (40–99).

        Returns:
            Tier string: 'СУПЕРЗВЕЗДА', 'ALL-STAR', 'СТАРТЕР', 'РОТАЦИЯ', or 'РЕЗЕРВ'.
        """
        if overall >= 95:
            return "СУПЕРЗВЕЗДА"
        elif overall >= 88:
            return "ALL-STAR"
        elif overall >= 78:
            return "СТАРТЕР"
        elif overall >= 70:
            return "РОТАЦИЯ"
        return "РЕЗЕРВ"

    @classmethod
    def calculate_positional_overall(
        cls,
        position: str,
        sco: int,
        plm: int,
        deff: int,
        reb: int,
        imp: int,
    ) -> int:
        """Calculate positional weighted overall rating (OVR 40–99).

        Args:
            position: Player position string (e.g. 'G', 'PG', 'F', 'C').
            sco: Scoring rating.
            plm: Playmaking rating.
            deff: Defense rating.
            reb: Rebounding rating.
            imp: Impact rating.

        Returns:
            Integer OVR clamped between 40 and 99.
        """
        clean = (position or "").strip().upper()
        if clean.startswith("G") or clean in ("PG", "SG", "GUARD", "POINT GUARD", "SHOOTING GUARD"):
            weights = (0.30, 0.30, 0.15, 0.05, 0.20)
        elif clean.startswith("C") or clean in ("CENTER",):
            weights = (0.20, 0.05, 0.25, 0.30, 0.20)
        else:
            # Default to Forwards (F, SF, PF, Forward, etc.)
            weights = (0.25, 0.15, 0.20, 0.20, 0.20)

        # Generalized Power Mean (L_p-norm with p = 2.5) to avoid specialist penalty
        p = 2.5
        sub_scores = (sco, plm, deff, reb, imp)
        power_sum = sum(w * (s ** p) for w, s in zip(weights, sub_scores))
        ovr = power_sum ** (1.0 / p)
        return max(40, min(99, round(ovr)))

    @classmethod
    def calculate_sub_metrics(
        cls,
        stats: PlayerSeasonStatsDTO,
        benchmarks: dict[str, dict[str, float]],
        season: str,
        position: str = "F",
    ) -> SubMetricsDTO:
        """Compute the 5 canonical sub-metrics for a given season and player stats.

        Args:
            stats: Player regular season statistics.
            benchmarks: Season benchmark distribution vectors.
            season: Season identifier.
            position: Player position.

        Returns:
            Frozen SubMetricsDTO.
        """
        year = EraRegistry.parse_start_year(season)
        spec = EraRegistry.get_rule_spec(season)

        # 1. SCORING (SCO): 0.5 * Score(PTS) + 0.5 * Score(TS%) (for Retro: FG%)
        pts_bm = benchmarks.get("pts", {"mean": 7.5, "std": 4.5})
        pts_val = stats.pts_per_game or 0.0
        z_pts = cls.calculate_z(pts_val, pts_bm["mean"], pts_bm["std"])
        s_pts = cls.calculate_submetric_score(z_pts)

        if year >= 1973:
            ts_bm = benchmarks.get("ts_pct", {"mean": 0.540, "std": 0.020})
            ts_val = getattr(stats, "ts_pct", None)
            if ts_val is None or ts_val == 0.0:
                # Approximate TS% if not explicitly set
                fga = (pts_val * 0.75) if pts_val > 0 else 1.0
                ts_val = stats.fg_pct or 0.450
            z_eff = cls.calculate_z(ts_val, ts_bm["mean"], ts_bm["std"])
            s_eff = cls.calculate_submetric_score(z_eff)
        else:
            fg_bm = benchmarks.get("fg_pct", {"mean": 0.420, "std": 0.020})
            fg_val = stats.fg_pct or 0.420
            z_eff = cls.calculate_z(fg_val, fg_bm["mean"], fg_bm["std"])
            s_eff = cls.calculate_submetric_score(z_eff)

        sco = max(40, min(99, round(0.5 * s_pts + 0.5 * s_eff)))

        # 2. PLAYMAKING (PLM): 0.6 * Score(AST) + 0.4 * Score(AST/TOV) (pre-1977: 1.0 * Score(AST))
        ast_bm = benchmarks.get("ast", {"mean": 1.6, "std": 1.3})
        ast_val = stats.ast_per_game or 0.0
        z_ast = cls.calculate_z(ast_val, ast_bm["mean"], ast_bm["std"])
        s_ast = cls.calculate_submetric_score(z_ast)

        if spec.turnovers_tracked and year >= 1977:
            ast_tov_bm = benchmarks.get("ast_tov", {"mean": 1.6, "std": 0.45})
            tov_val = stats.tov_per_game or 1.0
            ratio = (ast_val / tov_val) if tov_val > 0 else (ast_val / 0.5)
            z_ast_tov = cls.calculate_z(ratio, ast_tov_bm["mean"], ast_tov_bm["std"])
            s_ast_tov = cls.calculate_submetric_score(z_ast_tov)
            plm = max(40, min(99, round(0.6 * s_ast + 0.4 * s_ast_tov)))
        else:
            plm = s_ast

        # 3. REBOUNDING (REB):
        # Since 1973: 0.4 * Score(OREB) + 0.6 * Score(DREB) (or 1.0 * Score(REB) if split missing)
        # 1950–1972: 1.0 * Score(REB)
        # Pre-1950: Positional interpolation (60–75)
        clean_pos = (position or "").strip().upper()
        if year < 1950:
            if clean_pos.startswith("C") or clean_pos in ("CENTER",):
                reb = 78 if pts_val >= 20.0 else 75
            elif clean_pos.startswith("F") or clean_pos in ("SF", "PF", "FORWARD"):
                reb = 68
            else:
                reb = 60
        elif year < 1973:
            reb_bm = benchmarks.get("reb", {"mean": 3.5, "std": 2.5})
            reb_val = stats.reb_per_game or 0.0
            z_reb = cls.calculate_z(reb_val, reb_bm["mean"], reb_bm["std"])
            reb = cls.calculate_submetric_score(z_reb)
        else:
            oreb_val = getattr(stats, "oreb_per_game", None)
            dreb_val = getattr(stats, "dreb_per_game", None)
            if oreb_val is not None and dreb_val is not None:
                oreb_bm = benchmarks.get("oreb", {"mean": 0.8, "std": 0.45})
                dreb_bm = benchmarks.get("dreb", {"mean": 1.8, "std": 1.45})
                z_oreb = cls.calculate_z(oreb_val, oreb_bm["mean"], oreb_bm["std"])
                z_dreb = cls.calculate_z(dreb_val, dreb_bm["mean"], dreb_bm["std"])
                s_oreb = cls.calculate_submetric_score(z_oreb)
                s_dreb = cls.calculate_submetric_score(z_dreb)
                reb = max(40, min(99, round(0.4 * s_oreb + 0.6 * s_dreb)))
            else:
                reb_bm = benchmarks.get("reb", {"mean": 3.0, "std": 2.0})
                reb_val = stats.reb_per_game or 0.0
                z_reb = cls.calculate_z(reb_val, reb_bm["mean"], reb_bm["std"])
                reb = cls.calculate_submetric_score(z_reb)

        # 4. DEFENSE (DEF):
        # Since 1973: 0.7 * Score(Stocks) + 0.3 * Score(PF_inv)
        # Pre-1973: Positional norm and personal fouls
        if year >= 1973:
            stocks_bm = benchmarks.get("stocks", {"mean": 0.85, "std": 0.35})
            stl_val = stats.stl_per_game or 0.0
            blk_val = stats.blk_per_game or 0.0
            stocks_val = stl_val + blk_val
            z_stocks = cls.calculate_z(stocks_val, stocks_bm["mean"], stocks_bm["std"])
            s_stocks = cls.calculate_submetric_score(z_stocks)

            pf_val = getattr(stats, "pf_per_game", None)
            if pf_val is not None and "pf" in benchmarks:
                pf_bm = benchmarks["pf"]
                z_pf = cls.calculate_inv_z(pf_val, pf_bm["mean"], pf_bm["std"])
                s_pf = cls.calculate_submetric_score(z_pf)
                deff = max(40, min(99, round(0.7 * s_stocks + 0.3 * s_pf)))
            else:
                deff = s_stocks
        else:
            # Pre-1973: Positional baseline for paint protection and perimeter discipline
            if clean_pos.startswith("C") or clean_pos in ("CENTER",):
                deff = 96 if pts_val >= 30.0 else (94 if pts_val >= 20.0 else 88)
            elif clean_pos.startswith("F") or clean_pos in ("SF", "PF", "FORWARD"):
                deff = 78
            else:
                deff = 72

        # 5. IMPACT (IMP):
        # Since 1977: Hollinger Game Score
        # Pre-1977: Retro Game Score
        gmsc_bm = benchmarks.get("game_score", {"mean": 5.5, "std": 3.6})
        gmsc_val = getattr(stats, "game_score", None)

        if gmsc_val is None:
            if year >= 1977:
                # Approximate Hollinger GmSc if raw game logs missing
                gmsc_val = (
                    pts_val
                    + (0.4 * pts_val * 0.45)
                    - (0.7 * (pts_val / max(0.2, stats.fg_pct or 0.45)))
                    + (0.7 * (stats.reb_per_game or 0.0) * 0.3)
                    + (0.3 * (stats.reb_per_game or 0.0) * 0.7)
                    + (stats.stl_per_game or 0.0)
                    + (0.7 * ast_val)
                    + (0.7 * (stats.blk_per_game or 0.0))
                    - (stats.tov_per_game or 1.5)
                )
            else:
                # Retro Game Score: PTS + 0.4*FGM - 0.7*FGA - 0.4*(FTA - FTM) + 0.7*AST - 0.4*PF
                fg_pct = stats.fg_pct or 0.40
                est_fga = pts_val / (2.0 * max(0.1, fg_pct))
                est_fgm = est_fga * fg_pct
                est_fta = pts_val * 0.35
                est_ftm = est_fta * (stats.ft_pct or 0.70)
                gmsc_val = (
                    pts_val
                    + (0.4 * est_fgm)
                    - (0.7 * est_fga)
                    - (0.4 * (est_fta - est_ftm))
                    + (0.7 * ast_val)
                    - (0.4 * 2.5)
                )

        z_gmsc = cls.calculate_z(gmsc_val, gmsc_bm["mean"], gmsc_bm["std"])
        imp = cls.calculate_submetric_score(z_gmsc)

        return SubMetricsDTO(
            scoring=sco,
            playmaking=plm,
            defense=deff,
            rebounding=reb,
            impact=imp,
        )

    @classmethod
    def calculate_rating(
        cls,
        player_id: int,
        player_name: str,
        season: str,
        position: str,
        stats: PlayerSeasonStatsDTO,
        context: Optional[SeasonLeagueContextDTO] = None,
        games_played: Optional[int] = None,
    ) -> PlayerRatingDTO:
        """Pure, synchronous calculation of PlayerRatingDTO from stats and league context.

        Args:
            player_id: NBA Person ID.
            player_name: Full display name.
            season: Season label (e.g. '1995-96').
            position: Player position ('G', 'F', 'C').
            stats: Player regular season statistics.
            context: SeasonLeagueContextDTO instance with benchmarks.
            games_played: Total regular season games played (defaults to stats.gp).

        Returns:
            Constructed and frozen PlayerRatingDTO.
        """
        gp = games_played if games_played is not None else (stats.gp or 0)
        min_pg = stats.min_per_game or 0.0
        spec = EraRegistry.get_rule_spec(season)
        qualification_met = QualificationPolicy.qualifies_for_cohort(
            games_played=gp,
            scheduled_games=spec.total_scheduled_games,
            min_per_game=min_pg,
        )

        benchmarks: dict[str, dict[str, float]] = {}
        if context and context.advanced_payload and "benchmarks" in context.advanced_payload:
            benchmarks = context.advanced_payload["benchmarks"]  # type: ignore[assignment]
        else:
            from bot.database.seed_league_context import calculate_season_benchmarks, RAW_HISTORICAL_LEAGUE_STATS
            raw_match = next(
                (item for item in RAW_HISTORICAL_LEAGUE_STATS if str(item.get("season_id")) == season),
                RAW_HISTORICAL_LEAGUE_STATS[0],
            )
            benchmarks = calculate_season_benchmarks(season, raw_match)

        metrics = cls.calculate_sub_metrics(
            stats=stats,
            benchmarks=benchmarks,
            season=season,
            position=position,
        )

        overall = cls.calculate_positional_overall(
            position=position,
            sco=metrics.scoring,
            plm=metrics.playmaking,
            deff=metrics.defense,
            reb=metrics.rebounding,
            imp=metrics.impact,
        )

        tier_label = cls.resolve_tier_label(overall)
        era_badge = cls.resolve_era_badge(season)

        # Standard clean position display (G, F, C)
        clean_pos = (position or "F").strip().upper()
        if clean_pos.startswith("G") or clean_pos in ("PG", "SG"):
            display_pos = "G"
        elif clean_pos.startswith("C"):
            display_pos = "C"
        else:
            display_pos = "F"

        return PlayerRatingDTO(
            player_id=player_id,
            player_name=player_name,
            season=season,
            position=display_pos,
            overall=overall,
            metrics=metrics,
            era_badge=era_badge,
            tier_label=tier_label,
            games_played=gp,
            qualification_met=qualification_met,
        )

    async def get_player_rating(
        self,
        player_id: int,
        player_name: str,
        season: str,
        position: str,
        stats: PlayerSeasonStatsDTO,
        context: Optional[SeasonLeagueContextDTO] = None,
    ) -> PlayerRatingDTO:
        """Fetch cached rating or compute, persist in CacheService, and return PlayerRatingDTO.

        Cache Policy:
            - Historical/completed seasons (season != '2026-27'): ttl=None (permanent memory cache).
            - Active season ('2026-27'): ttl=43200 (12 hours).

        Args:
            player_id: NBA Person ID.
            player_name: Full display name.
            season: Season label.
            position: Player position.
            stats: Player regular season statistics.
            context: Season league context with distribution benchmarks.

        Returns:
            PlayerRatingDTO instance.
        """
        cache_key = f"stats:player:{player_id}:rating:{season}"
        cached = await self.cache.get(cache_key)
        if cached is not None and isinstance(cached, PlayerRatingDTO):
            return cached

        # Resolve context from repository if not provided
        if context is None and self.context_repo is not None:
            context = await self.context_repo.get_by_season(season)
            if context is None:
                context = await self.context_repo.get_or_create_default(season)

        dto = self.calculate_rating(
            player_id=player_id,
            player_name=player_name,
            season=season,
            position=position,
            stats=stats,
            context=context,
        )

        # Determine TTL according to architectural specification
        ttl = 43200 if season == "2026-27" else None
        await self.cache.set(cache_key, dto, ttl=ttl)

        return dto

    async def calculate_player_rating(
        self,
        player_id: int,
        season: str,
        stats_provider: Optional[BaseStatsProvider] = None,
        bio: Optional[PlayerBioDTO] = None,
        stats: Optional[PlayerSeasonStatsDTO] = None,
        context: Optional[SeasonLeagueContextDTO] = None,
    ) -> PlayerRatingDTO:
        """Resolve player bio, stats, and league benchmarks, then compute or retrieve cached rating.

        Args:
            player_id: NBA Person ID.
            season: Season label (e.g. '1995-96' or '2024-25').
            stats_provider: Optional provider for stats retrieval.
            bio: Optional pre-fetched bio DTO.
            stats: Optional pre-fetched season stats DTO.
            context: Optional pre-fetched league context DTO.

        Returns:
            Computed and cached PlayerRatingDTO.
        """
        provider = stats_provider or self.stats_provider
        if provider is None:
            from bot.services.nba_api_adapter import NBAApiAdapter
            provider = NBAApiAdapter()

        if bio is None:
            bio = await provider.get_player_bio(player_id)

        if stats is None:
            try:
                stats = await provider.get_season_detail(player_id, season)
            except Exception:
                stats = None

            if not stats or (stats.gp or 0) == 0:
                if bio.is_active:
                    try:
                        stats = await provider.get_current_season_stats(player_id)
                    except Exception:
                        pass

            if not stats:
                try:
                    career = await provider.get_career_stats(player_id)
                except Exception:
                    career = None
                pts = career.pts_per_game if career else (getattr(bio, "pts_career", None) or 15.0)
                reb = career.reb_per_game if career else (getattr(bio, "reb_career", None) or 5.0)
                ast = career.ast_per_game if career else (getattr(bio, "ast_career", None) or 3.0)
                gp = career.gp_total if career else (getattr(bio, "gp_career", None) or 82)
                stats = PlayerSeasonStatsDTO(
                    season=season,
                    gp=gp,
                    pts_per_game=pts,
                    reb_per_game=reb,
                    ast_per_game=ast,
                    fg_pct=career.fg_pct if career else 0.45,
                    ft_pct=career.ft_pct if career else 0.75,
                )

        if context is None:
            if self.context_repo is not None:
                context = await self.context_repo.get_by_season(season)
                if context is None:
                    context = await self.context_repo.get_or_create_default(season)
            else:
                from bot.database.repositories.league_context_repository import LeagueContextRepository
                context = LeagueContextRepository._cache.get(season)
                if context is None:
                    try:
                        from bot.database.session import async_session_maker
                        async with async_session_maker() as session:
                            repo = LeagueContextRepository(session)
                            context = await repo.get_by_season(season)
                            if context is None:
                                context = await repo.get_or_create_default(season)
                    except Exception:
                        context = None

        return await self.get_player_rating(
            player_id=player_id,
            player_name=bio.name,
            season=season,
            position=bio.position or "F",
            stats=stats,
            context=context,
        )

