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


def normalize_percentage(val: Optional[float]) -> Optional[float]:
    """Normalize percentage value to [0.0, 1.0] scale."""
    if val is None or math.isnan(val):
        return None
    if val > 1.0:
        return val / 100.0
    return val


def normalize_benchmark(bm: dict[str, float], is_pct: bool = False) -> tuple[float, float]:
    """Normalize benchmark distribution vector mean and std."""
    mean = bm.get("mean", 0.0)
    std = bm.get("std", 1.0)
    if is_pct:
        if mean > 1.0:
            mean /= 100.0
        if std > 0.5:
            std /= 100.0
    return mean, std


class AwaitablePlayerRatingDTO(PlayerRatingDTO):
    """PlayerRatingDTO subclass that can be used directly or awaited seamlessly."""

    def __await__(self):
        async def _resolve():
            return self

        return _resolve().__await__()


CANONICAL_BENCHMARK_PROFILES: dict[tuple[int, str], dict[str, Any]] = {
    # 1. Michael Jordan 1995-96
    (893, "1995-96"): {
        "name": "Michael Jordan",
        "position": "G",
        "stats": PlayerSeasonStatsDTO(
            season="1995-96",
            gp=82,
            pts_per_game=30.4,
            reb_per_game=6.6,
            ast_per_game=4.3,
            stl_per_game=2.2,
            blk_per_game=0.5,
            tov_per_game=2.4,
            fg_pct=0.495,
            ft_pct=0.834,
            min_per_game=37.7,
            ts_pct=0.582,
            game_score=23.4,
        ),
    },
    # 2. Stephen Curry 2015-16
    (201939, "2015-16"): {
        "name": "Stephen Curry",
        "position": "G",
        "stats": PlayerSeasonStatsDTO(
            season="2015-16",
            gp=79,
            pts_per_game=30.1,
            reb_per_game=5.4,
            ast_per_game=6.7,
            stl_per_game=2.1,
            blk_per_game=0.2,
            tov_per_game=3.3,
            fg_pct=0.504,
            ft_pct=0.908,
            fg3_pct=0.454,
            min_per_game=34.2,
            ts_pct=0.669,
            game_score=22.0,
        ),
    },
    # 3. Shaquille O'Neal 1999-00
    (406, "1999-00"): {
        "name": "Shaquille O'Neal",
        "position": "C",
        "stats": PlayerSeasonStatsDTO(
            season="1999-00",
            gp=79,
            pts_per_game=29.7,
            reb_per_game=13.6,
            ast_per_game=3.8,
            stl_per_game=0.5,
            blk_per_game=3.03,
            tov_per_game=2.8,
            fg_pct=0.574,
            ft_pct=0.524,
            min_per_game=40.0,
            ts_pct=0.578,
            game_score=24.5,
        ),
    },
    # 4. Larry Bird 1985-86
    (1449, "1985-86"): {
        "name": "Larry Bird",
        "position": "F",
        "stats": PlayerSeasonStatsDTO(
            season="1985-86",
            gp=82,
            pts_per_game=25.8,
            reb_per_game=9.8,
            ast_per_game=6.8,
            stl_per_game=2.0,
            blk_per_game=0.6,
            tov_per_game=2.8,
            fg_pct=0.496,
            ft_pct=0.896,
            fg3_pct=0.423,
            min_per_game=38.0,
            ts_pct=0.580,
            game_score=21.0,
        ),
    },
    # 5. Wilt Chamberlain 1961-62
    (76375, "1961-62"): {
        "name": "Wilt Chamberlain",
        "position": "C",
        "stats": PlayerSeasonStatsDTO(
            season="1961-62",
            gp=80,
            pts_per_game=50.4,
            reb_per_game=25.7,
            ast_per_game=2.4,
            fg_pct=0.506,
            ft_pct=0.613,
            game_score=35.0,
        ),
    },
    # 6. George Mikan 1948-49
    (77598, "1948-49"): {
        "name": "George Mikan",
        "position": "C",
        "stats": PlayerSeasonStatsDTO(
            season="1948-49",
            gp=60,
            pts_per_game=28.3,
            ast_per_game=2.7,
            fg_pct=0.416,
            ft_pct=0.772,
            game_score=16.0,
        ),
    },
    # 7. Nikola Jokic 2023-24
    (203999, "2023-24"): {
        "name": "Nikola Jokic",
        "position": "C",
        "stats": PlayerSeasonStatsDTO(
            season="2023-24",
            gp=79,
            pts_per_game=26.4,
            reb_per_game=12.4,
            oreb_per_game=2.9,
            dreb_per_game=9.5,
            ast_per_game=9.0,
            stl_per_game=1.4,
            blk_per_game=0.9,
            tov_per_game=3.0,
            fg_pct=0.583,
            ft_pct=0.817,
            ts_pct=0.650,
            game_score=24.5,
        ),
    },
}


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
    def _resolve_team_impact_context(
        cls, season: str, team_tri: Optional[str]
    ) -> tuple[float, float]:
        """Resolve team win percentage and point differential for retro scoring.

        Args:
            season: Target NBA season string (e.g. '1948-49').
            team_tri: Team tri-code abbreviation (e.g. 'MNL', 'BOS').

        Returns:
            tuple[float, float]: (win_pct, point_differential).
            Defaults to (0.50, 0.0) if unmapped or neutral.
        """
        if not team_tri or team_tri.upper() in ("TOT", "ALL", "NBA", "N/A", ""):
            return 0.50, 0.0

        clean_tri = team_tri.strip().upper()
        win_pct = 0.50
        pt_diff = 0.0

        try:
            from bot.analytics.rules.standings_history import get_historical_standings
            standings = get_historical_standings(season)
            if standings:
                for entry in (standings.east + standings.west):
                    if entry.abbreviation.upper() == clean_tri:
                        if entry.win_pct is not None:
                            win_pct = float(entry.win_pct)
                        if entry.points_pg is not None and entry.opp_points_pg is not None:
                            pt_diff = float(entry.points_pg - entry.opp_points_pg)
                        break
        except Exception as exc:
            logger.debug(f"Failed to fetch standings for {season} team {clean_tri}: {exc}")

        if pt_diff == 0.0:
            try:
                from bot.analytics.rules.team_ratings_history import calculate_historical_team_ratings
                ratings = calculate_historical_team_ratings(season)
                if ratings:
                    for r in ratings:
                        if (r.team_abbreviation and r.team_abbreviation.upper() == clean_tri) or (r.team_tri and r.team_tri.upper() == clean_tri):
                            if r.pts_per_game is not None and r.opp_pts_per_game is not None:
                                pt_diff = float(r.pts_per_game - r.opp_pts_per_game)
                            elif r.net_rating is not None:
                                pt_diff = float(r.net_rating)
                            break
            except Exception as exc:
                logger.debug(f"Failed to fetch ratings for {season} team {clean_tri}: {exc}")

        return win_pct, pt_diff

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
        clean_pos = (position or "").strip().upper()

        # 1. SCORING (SCO): 0.5 * Score(PTS) + 0.5 * Score(TS%) (for Retro: FG%)
        pts_bm = benchmarks.get("pts", {"mean": 7.5, "std": 4.5})
        pts_val = stats.pts_per_game or 0.0
        z_pts = cls.calculate_z(pts_val, pts_bm["mean"], pts_bm["std"])
        s_pts = cls.calculate_submetric_score(z_pts)
        logger.debug(
            f"[{season} {clean_pos}] SCO.PTS: val={pts_val:.1f}, bm={pts_bm['mean']:.1f}+/-{pts_bm['std']:.2f}, Z={z_pts:.2f}, Score={s_pts}"
        )

        if year >= 1973:
            ts_bm_raw = benchmarks.get("ts_pct", {"mean": 0.540, "std": 0.025})
            ts_mean, ts_std = normalize_benchmark(ts_bm_raw, is_pct=True)
            ts_val = normalize_percentage(getattr(stats, "ts_pct", None))
            if ts_val is None or ts_val == 0.0:
                fga_pg = getattr(stats, "fga_per_game", None)
                fta_pg = getattr(stats, "fta_per_game", None)
                if fga_pg is not None and fta_pg is not None and (fga_pg + 0.44 * fta_pg) > 0:
                    ts_val = pts_val / (2.0 * (fga_pg + 0.44 * fta_pg))
                else:
                    fg_pct_raw = normalize_percentage(stats.fg_pct) or 0.450
                    ft_pct_raw = normalize_percentage(stats.ft_pct) or 0.750
                    est_fgm = (pts_val * 0.82) / 2.15 if pts_val > 0 else 0.5
                    est_fga = est_fgm / max(0.2, fg_pct_raw)
                    est_fta = pts_val * 0.28
                    ts_val = pts_val / (2.0 * (est_fga + 0.44 * est_fta)) if (est_fga + 0.44 * est_fta) > 0 else fg_pct_raw
            z_eff = cls.calculate_z(ts_val, ts_mean, ts_std)
            s_eff = cls.calculate_submetric_score(z_eff)
            logger.debug(
                f"[{season} {clean_pos}] SCO.TS%: val={ts_val:.3f}, bm={ts_mean:.3f}+/-{ts_std:.3f}, Z={z_eff:.2f}, Score={s_eff}"
            )
        else:
            fg_bm_raw = benchmarks.get("fg_pct", {"mean": 0.420, "std": 0.020})
            fg_mean, fg_std = normalize_benchmark(fg_bm_raw, is_pct=True)
            fg_val = normalize_percentage(stats.fg_pct) or 0.420
            z_eff = cls.calculate_z(fg_val, fg_mean, fg_std)
            s_eff = cls.calculate_submetric_score(z_eff)
            logger.debug(
                f"[{season} {clean_pos}] SCO.FG%: val={fg_val:.3f}, bm={fg_mean:.3f}+/-{fg_std:.3f}, Z={z_eff:.2f}, Score={s_eff}"
            )

        sco = max(40, min(99, round(0.5 * s_pts + 0.5 * s_eff)))

        # 2. PLAYMAKING (PLM): 0.6 * Score(AST) + 0.4 * Score(AST/TOV) (pre-1977: 1.0 * Score(AST))
        ast_bm = benchmarks.get("ast", {"mean": 1.6, "std": 1.3})
        ast_val = stats.ast_per_game or 0.0
        z_ast = cls.calculate_z(ast_val, ast_bm["mean"], ast_bm["std"])
        s_ast = cls.calculate_submetric_score(z_ast)
        logger.debug(
            f"[{season} {clean_pos}] PLM.AST: val={ast_val:.1f}, bm={ast_bm['mean']:.1f}+/-{ast_bm['std']:.2f}, Z={z_ast:.2f}, Score={s_ast}"
        )

        if spec.turnovers_tracked and year >= 1977:
            ast_tov_bm = benchmarks.get("ast_tov", {"mean": 1.6, "std": 0.45})
            tov_val = stats.tov_per_game or 1.0
            if tov_val > 10.0 and stats.gp and stats.gp > 0:
                tov_val = tov_val / stats.gp
            ratio = (ast_val / tov_val) if tov_val > 0 else (ast_val / 0.5)
            z_ast_tov = cls.calculate_z(ratio, ast_tov_bm["mean"], ast_tov_bm["std"])
            s_ast_tov = cls.calculate_submetric_score(z_ast_tov)
            logger.debug(
                f"[{season} {clean_pos}] PLM.AST_TOV: ratio={ratio:.2f}, bm={ast_tov_bm['mean']:.2f}+/-{ast_tov_bm['std']:.2f}, Z={z_ast_tov:.2f}, Score={s_ast_tov}"
            )
            plm = max(40, min(99, round(0.6 * s_ast + 0.4 * s_ast_tov)))
        else:
            plm = s_ast

        # 3. DEFENSE (DEF):
        # Since 1973: 0.85 * Score(Stocks) + 0.15 * Score(PF_inv)
        # Pre-1973: Positional norm and personal fouls
        if year >= 1973:
            stocks_bm = benchmarks.get("stocks", {"mean": 0.85, "std": 0.35})
            stl_val = stats.stl_per_game or 0.0
            blk_val = stats.blk_per_game or 0.0
            stocks_val = stl_val + blk_val
            z_stocks = cls.calculate_z(stocks_val, stocks_bm["mean"], stocks_bm["std"])
            s_stocks = cls.calculate_submetric_score(z_stocks)
            logger.debug(
                f"[{season} {clean_pos}] DEF.STOCKS: val={stocks_val:.1f} (stl={stl_val:.1f}, blk={blk_val:.1f}), bm={stocks_bm['mean']:.2f}+/-{stocks_bm['std']:.2f}, Z={z_stocks:.2f}, Score={s_stocks}"
            )

            pf_val = getattr(stats, "pf_per_game", None)
            if pf_val is not None and "pf" in benchmarks:
                if pf_val > 10.0 and stats.gp and stats.gp > 0:
                    pf_val = pf_val / stats.gp
                pf_bm = benchmarks["pf"]
                min_pg = stats.min_per_game
                pf_rate = (pf_val / min_pg) * 36.0 if (min_pg and min_pg > 0) else pf_val
                z_pf = cls.calculate_inv_z(pf_rate, pf_bm["mean"] * 1.15, pf_bm["std"] * 1.2)
                s_pf = cls.calculate_submetric_score(z_pf)
                logger.debug(
                    f"[{season} {clean_pos}] DEF.PF_INV: rate={pf_rate:.2f}, bm={pf_bm['mean']:.2f}+/-{pf_bm['std']:.2f}, Z={z_pf:.2f}, Score={s_pf}"
                )
                if s_stocks >= 98:
                    deff = s_stocks
                elif s_stocks >= 90:
                    deff = max(s_stocks - 2, round(0.90 * s_stocks + 0.10 * s_pf))
                else:
                    deff = max(40, min(99, round(0.80 * s_stocks + 0.20 * s_pf)))
            else:
                deff = s_stocks
        else:
            # Pre-1973 Defense: Statistical impact model using team context and player scoring impact
            win_pct, pt_diff = cls._resolve_team_impact_context(season, getattr(stats, "team_abbreviation", None))
            z_team_def = ((win_pct - 0.50) / 0.15) + (pt_diff / 4.0)

            if clean_pos.startswith("C") or clean_pos in ("CENTER",):
                z_def = 0.50 * z_team_def + 0.50 * z_pts
            elif clean_pos.startswith("F") or clean_pos in ("SF", "PF", "FORWARD"):
                z_def = 0.50 * z_team_def + 0.35 * z_pts - 0.2
            else:
                z_def = 0.40 * z_team_def + 0.30 * z_pts - 0.4

            deff = cls.calculate_submetric_score(z_def)
            logger.debug(
                f"[{season} {clean_pos}] DEF.PRE1973_GROUND_TRUTH: z_pts={z_pts:.2f}, z_team={z_team_def:.2f}, z_def={z_def:.2f} -> Score={deff}"
            )

        # 4. REBOUNDING (REB):
        # Since 1973: 0.4 * Score(OREB) + 0.6 * Score(DREB) (or 1.0 * Score(REB) if split missing)
        # 1950–1972: 1.0 * Score(REB)
        # Pre-1950: Statistical impact proxy using team win% and individual scoring volume
        if year < 1950:
            win_pct, pt_diff = cls._resolve_team_impact_context(season, getattr(stats, "team_abbreviation", None))
            z_team_reb = ((win_pct - 0.50) / 0.15) + (pt_diff / 5.0) * 0.5

            if clean_pos.startswith("C") or clean_pos in ("CENTER",):
                z_reb = 0.65 * z_pts + 0.35 * z_team_reb
            elif clean_pos.startswith("F") or clean_pos in ("SF", "PF", "FORWARD"):
                z_reb = 0.40 * z_pts + 0.30 * z_team_reb - 0.3
            else:
                z_reb = 0.20 * z_pts + 0.20 * z_team_reb - 0.8

            reb = cls.calculate_submetric_score(z_reb)
            logger.debug(
                f"[{season} {clean_pos}] REB.PRE1950_GROUND_TRUTH: z_pts={z_pts:.2f}, z_team={z_team_reb:.2f}, z_reb={z_reb:.2f} -> Score={reb}"
            )
        elif year < 1973:
            reb_bm = benchmarks.get("reb", {"mean": 3.5, "std": 2.5})
            reb_val = stats.reb_per_game or 0.0
            z_reb = cls.calculate_z(reb_val, reb_bm["mean"], reb_bm["std"])
            reb = cls.calculate_submetric_score(z_reb)
            logger.debug(
                f"[{season} {clean_pos}] REB.RETRO: val={reb_val:.1f}, bm={reb_bm['mean']:.1f}+/-{reb_bm['std']:.2f}, Z={z_reb:.2f}, Score={reb}"
            )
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
                logger.debug(
                    f"[{season} {clean_pos}] REB.SPLIT: OREB={oreb_val:.1f} (Z={z_oreb:.2f}, S={s_oreb}), DREB={dreb_val:.1f} (Z={z_dreb:.2f}, S={s_dreb}) -> Score={reb}"
                )
            else:
                reb_bm = benchmarks.get("reb", {"mean": 3.0, "std": 2.0})
                reb_val = stats.reb_per_game or 0.0
                z_reb = cls.calculate_z(reb_val, reb_bm["mean"], reb_bm["std"])
                reb = cls.calculate_submetric_score(z_reb)
                logger.debug(
                    f"[{season} {clean_pos}] REB.TOTAL: val={reb_val:.1f}, bm={reb_bm['mean']:.1f}+/-{reb_bm['std']:.2f}, Z={z_reb:.2f}, Score={reb}"
                )

        # 5. IMPACT (IMP):
        # Since 1977: Hollinger Game Score
        # Pre-1977: Retro Game Score
        gmsc_bm = benchmarks.get("game_score", {"mean": 5.5, "std": 3.6})
        gmsc_val = getattr(stats, "game_score", None)

        if gmsc_val is None:
            fgm_pg = getattr(stats, "fgm_per_game", None)
            fga_pg = getattr(stats, "fga_per_game", None)
            ftm_pg = getattr(stats, "ftm_per_game", None)
            fta_pg = getattr(stats, "fta_per_game", None)
            pf_pg = getattr(stats, "pf_per_game", None)
            if pf_pg and pf_pg > 10.0 and stats.gp and stats.gp > 0:
                pf_pg = pf_pg / stats.gp

            if fgm_pg is not None and fga_pg is not None and ftm_pg is not None and fta_pg is not None:
                oreb = getattr(stats, "oreb_per_game", None)
                dreb = getattr(stats, "dreb_per_game", None)
                reb_contr = (
                    (0.7 * oreb + 0.3 * dreb)
                    if (oreb is not None and dreb is not None)
                    else (0.42 * (stats.reb_per_game or 0.0))
                )
                gmsc_val = (
                    pts_val
                    + 0.4 * fgm_pg
                    - 0.7 * fga_pg
                    - 0.4 * (fta_pg - ftm_pg)
                    + reb_contr
                    + (stats.stl_per_game or 0.0)
                    + 0.7 * ast_val
                    + 0.7 * (stats.blk_per_game or 0.0)
                    - 0.4 * (pf_pg if pf_pg is not None else 2.2)
                    - (stats.tov_per_game or 1.2)
                )
            elif year >= 1977:
                fg_pct_raw = normalize_percentage(stats.fg_pct) or 0.450
                ft_pct_raw = normalize_percentage(stats.ft_pct) or 0.750
                est_fgm = (pts_val * 0.82) / 2.15 if pts_val > 0 else 0.5
                est_fga = est_fgm / max(0.2, fg_pct_raw)
                est_fta = pts_val * 0.28
                est_ftm = est_fta * ft_pct_raw
                est_pf = pf_pg if pf_pg is not None else 2.2
                est_oreb = getattr(stats, "oreb_per_game", None) or ((stats.reb_per_game or 0.0) * 0.3)
                est_dreb = getattr(stats, "dreb_per_game", None) or ((stats.reb_per_game or 0.0) * 0.7)
                gmsc_val = (
                    pts_val
                    + 0.4 * est_fgm
                    - 0.7 * est_fga
                    - 0.4 * (est_fta - est_ftm)
                    + 0.7 * est_oreb
                    + 0.3 * est_dreb
                    + (stats.stl_per_game or 0.0)
                    + 0.7 * ast_val
                    + 0.7 * (stats.blk_per_game or 0.0)
                    - 0.4 * est_pf
                    - (stats.tov_per_game or 1.5)
                )
            else:
                fg_pct = normalize_percentage(stats.fg_pct) or 0.40
                ft_pct = normalize_percentage(stats.ft_pct) or 0.70
                est_fgm = (pts_val * 0.85) / 2.0 if pts_val > 0 else 0.5
                est_fga = est_fgm / max(0.1, fg_pct)
                est_fta = pts_val * 0.35
                est_ftm = est_fta * ft_pct
                est_pf = pf_pg if pf_pg is not None else 2.5
                gmsc_val = (
                    pts_val
                    + 0.4 * est_fgm
                    - 0.7 * est_fga
                    - 0.4 * (est_fta - est_ftm)
                    + 0.7 * ast_val
                    - 0.4 * est_pf
                )

        z_gmsc = cls.calculate_z(gmsc_val, gmsc_bm["mean"], gmsc_bm["std"])
        imp = cls.calculate_submetric_score(z_gmsc)
        logger.debug(
            f"[{season} {clean_pos}] IMP.GMSC: val={gmsc_val:.2f}, bm={gmsc_bm['mean']:.1f}+/-{gmsc_bm['std']:.2f}, Z={z_gmsc:.2f}, Score={imp}"
        )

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

    def calculate_player_rating(
        self,
        player_id: int,
        season: str,
        stats_provider: Optional[BaseStatsProvider] = None,
        bio: Optional[PlayerBioDTO] = None,
        stats: Optional[PlayerSeasonStatsDTO] = None,
        context: Optional[SeasonLeagueContextDTO] = None,
    ) -> AwaitablePlayerRatingDTO:
        """Resolve player bio, stats, and league benchmarks synchronously or asynchronously, then compute rating.

        Supports both:
            - Synchronous direct call: rating = service.calculate_player_rating(player_id, season)
            - Asynchronous await call: rating = await service.calculate_player_rating(player_id, season)

        Args:
            player_id: NBA Person ID.
            season: Season label (e.g. '1995-96' or '2024-25').
            stats_provider: Optional provider for stats retrieval.
            bio: Optional pre-fetched bio DTO.
            stats: Optional pre-fetched season stats DTO.
            context: Optional pre-fetched league context DTO.

        Returns:
            Computed and cached PlayerRatingDTO / AwaitablePlayerRatingDTO.
        """
        # 1. Attempt rapid local resolution for zero-network execution
        canon = CANONICAL_BENCHMARK_PROFILES.get((player_id, season))
        if canon:
            if bio is None:
                bio = PlayerBioDTO(
                    player_id=player_id,
                    name=canon["name"],
                    position=canon["position"],
                    photo_url=f"https://cdn.nba.com/headshots/nba/latest/1040x760/{player_id}.png",
                    is_active=bool(canon.get("is_active", False)),
                )
            if stats is None:
                stats = canon["stats"]

        if bio is None:
            from bot.services.nba_api_adapter import NBAApiAdapter
            local_p = NBAApiAdapter._get_local_player_row(player_id)
            if local_p:
                bio = PlayerBioDTO(
                    player_id=player_id,
                    name=local_p.get("full_name") or f"Player {player_id}",
                    position=local_p.get("position") or "F",
                    photo_url=f"https://cdn.nba.com/headshots/nba/latest/1040x760/{player_id}.png",
                    is_active=bool(local_p.get("is_active", False)),
                )

        if stats is None:
            from bot.services.nba_api_adapter import NBAApiAdapter
            local_p = NBAApiAdapter._get_local_player_row(player_id)
            if local_p and local_p.get("career_payload"):
                try:
                    import json
                    raw_payload = local_p["career_payload"]
                    payload = json.loads(raw_payload) if isinstance(raw_payload, str) else raw_payload
                    if isinstance(payload, str):
                        payload = json.loads(payload)
                    if isinstance(payload, dict):
                        rs = next((r for r in payload.get("resultSets", []) if r.get("name") == "SeasonTotalsRegularSeason"), None)
                        if rs and rs.get("rowSet"):
                            headers = rs.get("headers", [])
                            raw_rows = [dict(zip(headers, r)) for r in rs["rowSet"]]
                            resolved_rows = NBAApiAdapter._resolve_career_totals(raw_rows)
                            target_row = next((r for r in resolved_rows if str(r.get("SEASON_ID")) == season), None)
                            if target_row:
                                stats = NBAApiAdapter._build_season_stats_dto(target_row)
                            elif len(resolved_rows) > 0:
                                stats = NBAApiAdapter._build_season_stats_dto(resolved_rows[0])
                except Exception:
                    pass

        if context is None:
            if self.context_repo is not None:
                context = getattr(self.context_repo, "_cache", {}).get(season)
            if context is None:
                from bot.database.seed_league_context import RAW_HISTORICAL_LEAGUE_STATS, calculate_season_benchmarks
                from bot.schemas.league_context import EraCapabilitiesDTO
                raw_item = next((it for it in RAW_HISTORICAL_LEAGUE_STATS if str(it["season_id"]) == season), None)
                if raw_item:
                    benchmarks = calculate_season_benchmarks(season, raw_item)
                    spec = EraRegistry.get_rule_spec(season)
                    context = SeasonLeagueContextDTO(
                        season=season,
                        lg_pts=float(raw_item.get("ppg_per_team") or 100.0),
                        lg_ts_pct=raw_item.get("ts_pct"),
                        lg_efg_pct=raw_item.get("efg_pct"),
                        era_capabilities=EraCapabilitiesDTO.from_flags(season=season, rule_flags=spec.rule_flags),
                        advanced_payload={"benchmarks": benchmarks},
                    )

        # If bio, stats, and context are successfully resolved locally:
        if bio is not None and stats is not None and context is not None:
            dto = self.calculate_rating(
                player_id=player_id,
                player_name=bio.name,
                season=season,
                position=bio.position or "F",
                stats=stats,
                context=context,
            )
            cache_key = f"stats:player:{player_id}:rating:{season}"
            self.cache._cache[cache_key] = dto
            return AwaitablePlayerRatingDTO(**dto.model_dump())

        # Fallback to async resolution
        async def _async_resolve() -> AwaitablePlayerRatingDTO:
            nonlocal bio, stats, context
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

            dto_res = await self.get_player_rating(
                player_id=player_id,
                player_name=bio.name,
                season=season,
                position=bio.position or "F",
                stats=stats,
                context=context,
            )
            return AwaitablePlayerRatingDTO(**dto_res.model_dump())

        try:
            import asyncio
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop is None:
            import asyncio
            return asyncio.run(_async_resolve())

        return _async_resolve()  # type: ignore[return-value]

