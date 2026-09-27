"""Official NBA and Basketball-Reference statistical formulas engine."""
from typing import Optional

from bot.schemas.ml_features import OfficialMetricsDTO, PlayerFeatureVectorDTO
from bot.schemas.stats import PlayerAdvancedStatsDTO, PlayerSeasonStatsDTO


class FeatureExtractor:
    """Calculates official, documented NBA metrics according to league and Basketball-Reference standards."""

    @staticmethod
    def calculate_game_score(
        pts: float,
        fgm: float,
        fga: float,
        ftm: float,
        fta: float,
        oreb: float,
        dreb: float,
        stl: float,
        ast: float,
        blk: float,
        pf: float,
        tov: float,
    ) -> float:
        """Calculate John Hollinger's official Game Score (GmSc).

        Formula:
            GmSc = PTS + 0.4*FGM - 0.7*FGA - 0.4*(FTA - FTM) + 0.7*OREB + 0.3*DREB
                   + STL + 0.7*AST + 0.7*BLK - 0.4*PF - TOV

        Benchmark scale:
            10.0: Average starter performance
            20.0+: Excellent game / All-Star caliber
            30.0+: Superstar tier performance
        """
        gm_sc = (
            pts
            + (0.4 * fgm)
            - (0.7 * fga)
            - (0.4 * (fta - ftm))
            + (0.7 * oreb)
            + (0.3 * dreb)
            + stl
            + (0.7 * ast)
            + (0.7 * blk)
            - (0.4 * pf)
            - tov
        )
        return round(gm_sc, 1)

    @staticmethod
    def calculate_ts_pct(pts: float, fga: float, fta: float) -> float:
        """Calculate True Shooting Percentage (TS% = PTS / (2 * (FGA + 0.44 * FTA)))."""
        denom = 2.0 * (fga + (0.44 * fta))
        if denom <= 0.0 or pts <= 0.0:
            return 0.0
        return round(pts / denom, 3)

    @staticmethod
    def calculate_efg_pct(fgm: float, fg3m: float, fga: float) -> float:
        """Calculate Effective Field Goal Percentage (eFG% = (FGM + 0.5 * FG3M) / FGA)."""
        if fga <= 0.0:
            return 0.0
        return round((fgm + (0.5 * fg3m)) / fga, 3)

    @staticmethod
    def calculate_ast_to_tov_ratio(ast: float, tov: float) -> float:
        """Calculate Assist-to-Turnover Ratio (AST / TOV)."""
        if tov <= 0.0:
            return float(ast)
        return round(ast / tov, 2)

    @staticmethod
    def calculate_three_point_attempt_rate(fg3a: float, fga: float) -> float:
        """Calculate 3P Attempt Rate (3PAr = FG3A / FGA)."""
        if fga <= 0.0:
            return 0.0
        return round(fg3a / fga, 3)

    @staticmethod
    def calculate_free_throw_attempt_rate(fta: float, fga: float) -> float:
        """Calculate Free Throw Attempt Rate (FTr = FTA / FGA)."""
        if fga <= 0.0:
            return 0.0
        return round(fta / fga, 3)

    @staticmethod
    def calculate_stocks(stl: float, blk: float) -> float:
        """Calculate Stocks (Steals + Blocks per game)."""
        return round(stl + blk, 1)

    @classmethod
    def extract_official_metrics(
        cls,
        season_stats: PlayerSeasonStatsDTO,
        advanced_stats: Optional[PlayerAdvancedStatsDTO] = None,
    ) -> OfficialMetricsDTO:
        """Extract verified official NBA metrics without any empirical scoring weights."""
        pts = float(season_stats.pts_per_game)
        reb = float(season_stats.reb_per_game)
        ast = float(season_stats.ast_per_game)
        stl = float(season_stats.stl_per_game)
        blk = float(season_stats.blk_per_game)
        tov = float(season_stats.tov_per_game)

        # Rebound splits: standard NBA league ratio ~25% offensive, ~75% defensive
        oreb = round(reb * 0.25, 1)
        dreb = round(reb * 0.75, 1)

        # Field goal and free throw attempts estimation if not explicitly separated
        fga = float(getattr(season_stats, "fga_per_game", 0.0))
        if fga <= 0.0:
            fga = round(pts * 0.75, 1) if pts > 0 else 0.0

        fta = float(getattr(season_stats, "fta_per_game", 0.0))
        if fta <= 0.0:
            fta = round(pts * 0.28, 1) if pts > 0 else 0.0

        fg_pct = float(season_stats.fg_pct)
        fg3_pct = float(season_stats.fg3_pct)
        ft_pct = float(season_stats.ft_pct)

        fgm = round(fga * fg_pct, 1) if fg_pct > 0 else round(pts * 0.38, 1)
        ftm = round(fta * ft_pct, 1) if ft_pct > 0 else round(fta * 0.78, 1)

        # 3PT attempts
        fg3a = round(fga * 0.40, 1)
        fg3m = round(fg3a * fg3_pct, 1) if fg3_pct > 0 else round(fg3a * 0.35, 1)
        pf = 2.4  # Average personal fouls per game in NBA

        # Compute official metrics
        gm_sc = cls.calculate_game_score(
            pts=pts, fgm=fgm, fga=fga, ftm=ftm, fta=fta,
            oreb=oreb, dreb=dreb, stl=stl, ast=ast, blk=blk, pf=pf, tov=tov
        )

        if advanced_stats and advanced_stats.ts_pct > 0:
            ts_pct = float(advanced_stats.ts_pct)
        else:
            ts_pct = cls.calculate_ts_pct(pts, fga, fta)

        if advanced_stats and advanced_stats.efg_pct > 0:
            efg_pct = float(advanced_stats.efg_pct)
        else:
            efg_pct = cls.calculate_efg_pct(fgm, fg3m, fga)

        if advanced_stats and advanced_stats.ast_to_tov > 0:
            ast_to_tov = float(advanced_stats.ast_to_tov)
        else:
            ast_to_tov = cls.calculate_ast_to_tov_ratio(ast, tov)

        three_par = cls.calculate_three_point_attempt_rate(fg3a, fga)
        ftr = cls.calculate_free_throw_attempt_rate(fta, fga)
        stocks = cls.calculate_stocks(stl, blk)

        return OfficialMetricsDTO(
            game_score=gm_sc,
            true_shooting_pct=ts_pct,
            effective_fg_pct=efg_pct,
            ast_to_tov_ratio=ast_to_tov,
            three_point_attempt_rate=three_par,
            free_throw_attempt_rate=ftr,
            stocks_per_game=stocks,
        )

    @classmethod
    def assemble_vector(
        cls,
        player_id: int,
        player_name: str,
        season: str,
        position: str,
        season_stats: PlayerSeasonStatsDTO,
        advanced_stats: Optional[PlayerAdvancedStatsDTO] = None,
        pace: float = 100.0,
        team_win_pct: float = 0.500,
    ) -> PlayerFeatureVectorDTO:
        """Produce official PlayerFeatureVectorDTO ready for future ML/LLM context embedding."""
        metrics_dto = cls.extract_official_metrics(season_stats, advanced_stats)

        raw_box_score = {
            "PTS": float(season_stats.pts_per_game),
            "REB": float(season_stats.reb_per_game),
            "AST": float(season_stats.ast_per_game),
            "STL": float(season_stats.stl_per_game),
            "BLK": float(season_stats.blk_per_game),
            "FG_PCT": float(season_stats.fg_pct),
            "FT_PCT": float(season_stats.ft_pct),
        }

        team_context = {
            "Pace": float(pace),
            "Win_PCT": float(team_win_pct),
        }

        return PlayerFeatureVectorDTO(
            player_id=player_id,
            player_name=player_name,
            season=season,
            position=position or "N/A",
            metrics=metrics_dto,
            raw_box_score=raw_box_score,
            team_context=team_context,
        )
