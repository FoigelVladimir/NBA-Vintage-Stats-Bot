"""Deterministic percentile rating service providing era-adjusted sports scale ratings (OVR 40–99)."""
from __future__ import annotations

import logging
import math
from typing import Optional

from nba_model_lab.contracts import (
    AwaitablePlayerRatingDTO,
    PlayerRatingDTO,
    SubMetricsDTO,
)

logger = logging.getLogger(__name__)


def norm_cdf(z: float) -> float:
    """Standard normal cumulative distribution function approximation."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def calculate_submetric_score(z: float) -> int:
    """Convert standard score Z into 40-99 sports scale via percentile."""
    if math.isnan(z) or math.isinf(z):
        return 75
    percentile = norm_cdf(z)

    if percentile >= 0.5:
        scaled = (percentile - 0.5) / 0.5
        score = 75.0 + 24.0 * (scaled ** 0.75)
    else:
        scaled = (0.5 - percentile) / 0.5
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


class SimpleLabCache:
    """Isolated memory cache for model lab computations."""

    def __init__(self) -> None:
        self._cache: dict[str, object] = {}

    async def get(self, key: str) -> Optional[object]:
        return self._cache.get(key)

    async def set(self, key: str, value: object, ttl: Optional[int] = None) -> None:
        self._cache[key] = value

    async def delete(self, key: str) -> None:
        self._cache.pop(key, None)


CANONICAL_BENCHMARK_PROFILES: dict[str, object] = {}


class PercentileRatingService:
    """Calculates deterministic era-adjusted percentile ratings for NBA players without heuristic LLM guesses."""

    norm_cdf = staticmethod(norm_cdf)
    calculate_submetric_score = staticmethod(calculate_submetric_score)
    calculate_sigmoid_score = staticmethod(calculate_submetric_score)

    def __init__(
        self,
        cache_service: Optional[object] = None,
        context_repo: Optional[object] = None,
        stats_provider: Optional[object] = None,
    ) -> None:
        self.cache = cache_service or SimpleLabCache()
        self.context_repo = context_repo
        self.stats_provider = stats_provider

    @staticmethod
    def calculate_z(val: Optional[float], mean: float, std: float) -> float:
        """Calculate direct standard score Z with zero-variance protection."""
        if val is None or math.isnan(val) or std == 0.0 or abs(std) < 1e-9:
            return 0.0
        return (val - mean) / std

    @staticmethod
    def calculate_inv_z(val: Optional[float], mean: float, std: float) -> float:
        """Calculate inverse standard score Z (lower is better, e.g. TOV, PF)."""
        if val is None or math.isnan(val) or std == 0.0 or abs(std) < 1e-9:
            return 0.0
        return (mean - val) / std

    @staticmethod
    def resolve_era_badge(season: str) -> str:
        """Determine era visual badge based on start year."""
        year = 2024
        if season and "-" in season:
            try:
                year = int(season.split("-")[0])
            except ValueError:
                pass
        elif season and season[:4].isdigit():
            year = int(season[:4])

        if year >= 1979:
            return "🏀 СОВРЕМ."
        elif year >= 1973:
            return "📼 КЛАССИКА"
        return "📻 РЕТРО"

    @staticmethod
    def resolve_tier_label(overall: int) -> str:
        """Determine textual performance tier from overall rating."""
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
        """Calculate positional weighted overall rating (OVR 40–99)."""
        clean = (position or "").strip().upper()
        if clean.startswith("G") or clean in ("PG", "SG", "GUARD", "POINT GUARD", "SHOOTING GUARD"):
            weights = (0.30, 0.30, 0.15, 0.05, 0.20)
        elif clean.startswith("C") or clean in ("CENTER",):
            weights = (0.20, 0.05, 0.25, 0.30, 0.20)
        else:
            weights = (0.25, 0.15, 0.20, 0.20, 0.20)

        p = 2.5
        sub_scores = (sco, plm, deff, reb, imp)
        power_sum = sum(w * (s ** p) for w, s in zip(weights, sub_scores))
        ovr = power_sum ** (1.0 / p)
        return max(40, min(99, round(ovr)))

    @classmethod
    def _resolve_team_impact_context(
        cls, season: str, team_tri: Optional[str]
    ) -> tuple[float, float]:
        """Resolve team win percentage and point differential for retro scoring."""
        if not team_tri or team_tri.upper() in ("TOT", "ALL", "NBA", "N/A", ""):
            return 0.50, 0.0
        return 0.50, 0.0

    @classmethod
    def calculate_sub_metrics(
        cls,
        stats: object,
        benchmarks: dict[str, dict[str, float]],
        season: str,
        position: str = "F",
    ) -> SubMetricsDTO:
        """Compute the 5 canonical sub-metrics for a given season and player stats."""
        year = 2024
        if season and "-" in season:
            try:
                year = int(season.split("-")[0])
            except ValueError:
                pass
        clean_pos = (position or "").strip().upper()

        pts_bm = benchmarks.get("pts", {"mean": 7.5, "std": 4.5})
        pts_val = getattr(stats, "pts_per_game", 0.0) or 0.0
        z_pts = cls.calculate_z(pts_val, pts_bm["mean"], pts_bm["std"])
        s_pts = cls.calculate_submetric_score(z_pts)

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
                    fg_pct_raw = normalize_percentage(getattr(stats, "fg_pct", None)) or 0.450
                    ft_pct_raw = normalize_percentage(getattr(stats, "ft_pct", None)) or 0.750
                    est_fgm = (pts_val * 0.82) / 2.15 if pts_val > 0 else 0.5
                    est_fga = est_fgm / max(0.2, fg_pct_raw)
                    est_fta = pts_val * 0.28
                    ts_val = pts_val / (2.0 * (est_fga + 0.44 * est_fta)) if (est_fga + 0.44 * est_fta) > 0 else fg_pct_raw
            z_eff = cls.calculate_z(ts_val, ts_mean, ts_std)
            s_eff = cls.calculate_submetric_score(z_eff)
        else:
            fg_bm_raw = benchmarks.get("fg_pct", {"mean": 0.420, "std": 0.020})
            fg_mean, fg_std = normalize_benchmark(fg_bm_raw, is_pct=True)
            fg_val = normalize_percentage(getattr(stats, "fg_pct", None)) or 0.420
            z_eff = cls.calculate_z(fg_val, fg_mean, fg_std)
            s_eff = cls.calculate_submetric_score(z_eff)

        sco = max(40, min(99, round(0.5 * s_pts + 0.5 * s_eff)))

        ast_bm = benchmarks.get("ast", {"mean": 1.6, "std": 1.3})
        ast_val = getattr(stats, "ast_per_game", 0.0) or 0.0
        z_ast = cls.calculate_z(ast_val, ast_bm["mean"], ast_bm["std"])
        s_ast = cls.calculate_submetric_score(z_ast)

        if year >= 1977:
            ast_tov_bm = benchmarks.get("ast_tov", {"mean": 1.6, "std": 0.45})
            tov_val = getattr(stats, "tov_per_game", 1.0) or 1.0
            gp = getattr(stats, "gp", 0)
            if tov_val > 10.0 and gp and gp > 0:
                tov_val = tov_val / gp
            ratio = (ast_val / tov_val) if tov_val > 0 else (ast_val / 0.5)
            z_ast_tov = cls.calculate_z(ratio, ast_tov_bm["mean"], ast_tov_bm["std"])
            s_ast_tov = cls.calculate_submetric_score(z_ast_tov)
            plm = max(40, min(99, round(0.6 * s_ast + 0.4 * s_ast_tov)))
        else:
            plm = s_ast

        if year >= 1973:
            stocks_bm = benchmarks.get("stocks", {"mean": 0.85, "std": 0.35})
            stl_val = getattr(stats, "stl_per_game", 0.0) or 0.0
            blk_val = getattr(stats, "blk_per_game", 0.0) or 0.0
            stocks_val = stl_val + blk_val
            z_stocks = cls.calculate_z(stocks_val, stocks_bm["mean"], stocks_bm["std"])
            s_stocks = cls.calculate_submetric_score(z_stocks)

            pf_val = getattr(stats, "pf_per_game", None)
            gp = getattr(stats, "gp", 0)
            if pf_val is not None and "pf" in benchmarks:
                if pf_val > 10.0 and gp and gp > 0:
                    pf_val = pf_val / gp
                pf_bm = benchmarks["pf"]
                min_pg = getattr(stats, "min_per_game", 0.0)
                pf_rate = (pf_val / min_pg) * 36.0 if (min_pg and min_pg > 0) else pf_val
                z_pf = cls.calculate_inv_z(pf_rate, pf_bm["mean"] * 1.15, pf_bm["std"] * 1.2)
                s_pf = cls.calculate_submetric_score(z_pf)
                if s_stocks >= 98:
                    deff = s_stocks
                elif s_stocks >= 90:
                    deff = max(s_stocks - 2, round(0.90 * s_stocks + 0.10 * s_pf))
                else:
                    deff = max(40, min(99, round(0.80 * s_stocks + 0.20 * s_pf)))
            else:
                deff = s_stocks
        else:
            win_pct, pt_diff = cls._resolve_team_impact_context(season, getattr(stats, "team_abbreviation", None))
            z_team_def = ((win_pct - 0.50) / 0.15) + (pt_diff / 4.0)

            if clean_pos.startswith("C") or clean_pos in ("CENTER",):
                z_def = 0.50 * z_team_def + 0.50 * z_pts
            elif clean_pos.startswith("F") or clean_pos in ("SF", "PF", "FORWARD"):
                z_def = 0.50 * z_team_def + 0.35 * z_pts - 0.2
            else:
                z_def = 0.40 * z_team_def + 0.30 * z_pts - 0.4

            deff = cls.calculate_submetric_score(z_def)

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
        elif year < 1973:
            reb_bm = benchmarks.get("reb", {"mean": 3.5, "std": 2.5})
            reb_val = getattr(stats, "reb_per_game", 0.0) or 0.0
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
                reb_val = getattr(stats, "reb_per_game", 0.0) or 0.0
                z_reb = cls.calculate_z(reb_val, reb_bm["mean"], reb_bm["std"])
                reb = cls.calculate_submetric_score(z_reb)

        gmsc_bm = benchmarks.get("game_score", {"mean": 5.5, "std": 3.6})
        gmsc_val = getattr(stats, "game_score", None)

        if gmsc_val is None:
            fgm_pg = getattr(stats, "fgm_per_game", None)
            fga_pg = getattr(stats, "fga_per_game", None)
            ftm_pg = getattr(stats, "ftm_per_game", None)
            fta_pg = getattr(stats, "fta_per_game", None)
            pf_pg = getattr(stats, "pf_per_game", None)
            gp = getattr(stats, "gp", 0)
            if pf_pg and pf_pg > 10.0 and gp and gp > 0:
                pf_pg = pf_pg / gp

            if fgm_pg is not None and fga_pg is not None and ftm_pg is not None and fta_pg is not None:
                oreb = getattr(stats, "oreb_per_game", None)
                dreb = getattr(stats, "dreb_per_game", None)
                reb_contr = (
                    (0.7 * oreb + 0.3 * dreb)
                    if (oreb is not None and dreb is not None)
                    else (0.42 * (getattr(stats, "reb_per_game", 0.0) or 0.0))
                )
                gmsc_val = (
                    pts_val
                    + 0.4 * fgm_pg
                    - 0.7 * fga_pg
                    - 0.4 * (fta_pg - ftm_pg)
                    + reb_contr
                    + (getattr(stats, "stl_per_game", 0.0) or 0.0)
                    + 0.7 * ast_val
                    + 0.7 * (getattr(stats, "blk_per_game", 0.0) or 0.0)
                    - 0.4 * (pf_pg if pf_pg is not None else 2.2)
                    - (getattr(stats, "tov_per_game", 0.0) or 1.2)
                )
            elif year >= 1977:
                fg_pct_raw = normalize_percentage(getattr(stats, "fg_pct", None)) or 0.450
                ft_pct_raw = normalize_percentage(getattr(stats, "ft_pct", None)) or 0.750
                est_fgm = (pts_val * 0.82) / 2.15 if pts_val > 0 else 0.5
                est_fga = est_fgm / max(0.2, fg_pct_raw)
                est_fta = pts_val * 0.28
                est_ftm = est_fta * ft_pct_raw
                est_pf = pf_pg if pf_pg is not None else 2.2
                est_oreb = getattr(stats, "oreb_per_game", None) or ((getattr(stats, "reb_per_game", 0.0) or 0.0) * 0.3)
                est_dreb = getattr(stats, "dreb_per_game", None) or ((getattr(stats, "reb_per_game", 0.0) or 0.0) * 0.7)
                gmsc_val = (
                    pts_val
                    + 0.4 * est_fgm
                    - 0.7 * est_fga
                    - 0.4 * (est_fta - est_ftm)
                    + 0.7 * est_oreb
                    + 0.3 * est_dreb
                    + (getattr(stats, "stl_per_game", 0.0) or 0.0)
                    + 0.7 * ast_val
                    + 0.7 * (getattr(stats, "blk_per_game", 0.0) or 0.0)
                    - 0.4 * est_pf
                    - (getattr(stats, "tov_per_game", 0.0) or 1.5)
                )
            else:
                fg_pct = normalize_percentage(getattr(stats, "fg_pct", None)) or 0.40
                ft_pct = normalize_percentage(getattr(stats, "ft_pct", None)) or 0.70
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
        stats: object,
        context: Optional[object] = None,
        games_played: Optional[int] = None,
    ) -> Optional[PlayerRatingDTO]:
        """Pure synchronous calculation of PlayerRatingDTO from stats and league context."""
        advanced_payload = getattr(context, "advanced_payload", None)
        if advanced_payload is None:
            return None
        gp = games_played if games_played is not None else (getattr(stats, "gp", 0) or 0)
        min_pg = getattr(stats, "min_per_game", 0.0) or 0.0
        qualification_met = gp >= 10 and min_pg >= 5.0

        benchmarks: dict[str, dict[str, float]] = advanced_payload.get("benchmarks", {})
        if not benchmarks:
            return None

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
        stats: object,
        context: Optional[object] = None,
    ) -> Optional[PlayerRatingDTO]:
        """Fetch cached rating or compute, persist in cache, and return PlayerRatingDTO."""
        cache_key = f"stats:player:{player_id}:rating:{season}"
        cached = await self.cache.get(cache_key)
        if cached is not None and isinstance(cached, PlayerRatingDTO):
            return cached

        dto = self.calculate_rating(
            player_id=player_id,
            player_name=player_name,
            season=season,
            position=position,
            stats=stats,
            context=context,
        )

        if dto is None:
            return None

        ttl = 43200 if season == "2026-27" else None
        await self.cache.set(cache_key, dto, ttl=ttl)
        return dto

    def calculate_player_rating(
        self,
        player_id: int,
        season: str,
        stats_provider: Optional[object] = None,
        bio: Optional[object] = None,
        stats: Optional[object] = None,
        context: Optional[object] = None,
    ) -> Optional[AwaitablePlayerRatingDTO]:
        """Resolve player bio, stats, and context, then compute rating."""
        if bio is not None and stats is not None and context is not None:
            name = getattr(bio, "name", getattr(bio, "full_name", f"Player {player_id}"))
            pos = getattr(bio, "position", "F") or "F"
            dto = self.calculate_rating(
                player_id=player_id,
                player_name=name,
                season=season,
                position=pos,
                stats=stats,
                context=context,
            )
            if dto is None:
                return None
            cache_key = f"stats:player:{player_id}:rating:{season}"
            if hasattr(self.cache, "_cache"):
                self.cache._cache[cache_key] = dto
            return AwaitablePlayerRatingDTO(**dto.model_dump())

        async def _async_resolve() -> Optional[AwaitablePlayerRatingDTO]:
            nonlocal bio, stats, context
            provider = stats_provider or self.stats_provider
            if provider is not None:
                if bio is None and hasattr(provider, "get_player_bio"):
                    bio = await provider.get_player_bio(player_id)
                if stats is None and hasattr(provider, "get_season_detail"):
                    try:
                        stats = await provider.get_season_detail(player_id, season)
                    except Exception:
                        stats = None

            if bio is None or stats is None:
                return None

            name = getattr(bio, "name", getattr(bio, "full_name", f"Player {player_id}"))
            pos = getattr(bio, "position", "F") or "F"
            dto_res = await self.get_player_rating(
                player_id=player_id,
                player_name=name,
                season=season,
                position=pos,
                stats=stats,
                context=context,
            )
            return AwaitablePlayerRatingDTO(**dto_res.model_dump()) if dto_res is not None else None

        try:
            import asyncio
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop is None:
            import asyncio
            return asyncio.run(_async_resolve())

        return _async_resolve()  # type: ignore[return-value]
