"""Feature extraction and normalization pipeline for player statistical profiles."""
from typing import Optional

from bot.schemas.ml_features import (
    DefensiveFeaturesDTO,
    OffensiveFeaturesDTO,
    PlayerFeatureVectorDTO,
)
from bot.schemas.stats import PlayerAdvancedStatsDTO, PlayerSeasonStatsDTO


class FeatureExtractor:
    """Normalizes raw boxscore and advanced basketball metrics into an ML-ready feature vector."""

    @staticmethod
    def calculate_ts_pct(pts: float, fga: float, fta: float) -> float:
        """Calculate True Shooting Percentage (TS% = PTS / (2 * (FGA + 0.44 * FTA)))."""
        denom = 2.0 * (fga + (0.44 * fta))
        if denom <= 0.0 or pts <= 0.0:
            return 0.0
        return round(pts / denom, 3)

    @staticmethod
    def calculate_playmaking_factor(ast: float, tov: float) -> float:
        """Calculate playmaking factor: AST / (TOV + 0.1)."""
        return round(ast / (tov + 0.1), 2)

    @staticmethod
    def calculate_offense_score(pts: float, ts_pct: float, ast: float, tov: float) -> float:
        """Compute normalized Offense Score (0.0 - 100.0)."""
        raw = (pts * 1.8) + (ts_pct * 40.0) + (ast * 2.2) - (tov * 2.0)
        return min(100.0, max(0.0, round(raw, 1)))

    @staticmethod
    def calculate_defense_score(dreb: float, blk: float, stl: float, team_win_pct: float) -> float:
        """Compute normalized Defense Score (0.0 - 100.0)."""
        raw = (dreb * 2.5) + (blk * 8.0) + (stl * 9.0) + (team_win_pct * 20.0)
        return min(100.0, max(0.0, round(raw, 1)))


    @classmethod
    def extract_offensive_features(
        cls,
        season_stats: PlayerSeasonStatsDTO,
        advanced_stats: Optional[PlayerAdvancedStatsDTO] = None,
    ) -> tuple[OffensiveFeaturesDTO, float]:
        """Extract offensive profile and compute raw Offense Score.

        Formula:
            Offense Score = min(100.0, (PTS * 1.8) + (TS_PCT * 40.0) + (AST * 2.2) - (TOV * 2.0))
        """
        pts = float(season_stats.pts_per_game)
        ast = float(season_stats.ast_per_game)
        tov = float(season_stats.tov_per_game)
        fga = float(season_stats.fga_per_game) if hasattr(season_stats, "fga_per_game") else (pts * 0.7)
        fta = float(season_stats.fta_per_game) if hasattr(season_stats, "fta_per_game") else (pts * 0.25)

        if advanced_stats and advanced_stats.ts_pct:
            ts_pct = float(advanced_stats.ts_pct)
        else:
            ts_pct = cls.calculate_ts_pct(pts, fga, fta)

        usg_pct = float(advanced_stats.usg_pct) if advanced_stats and advanced_stats.usg_pct else round(pts * 1.1, 1)
        playmaking_factor = round(ast / (tov + 0.1), 2)

        raw_offense_score = (pts * 1.8) + (ts_pct * 40.0) + (ast * 2.2) - (tov * 2.0)
        offense_score = min(100.0, max(0.0, round(raw_offense_score, 1)))

        dto = OffensiveFeaturesDTO(
            scoring_volume=pts,
            true_shooting_pct=ts_pct,
            usage_rate=usg_pct,
            playmaking_factor=playmaking_factor,
            scoring_efficiency_score=offense_score,
        )
        return dto, offense_score

    @classmethod
    def extract_defensive_features(
        cls,
        season_stats: PlayerSeasonStatsDTO,
        team_win_pct: float = 0.500,
    ) -> tuple[DefensiveFeaturesDTO, float]:
        """Extract defensive profile and compute raw Defense Score.

        Formula:
            Defense Score = min(100.0, (DREB * 2.5) + (BLK * 8.0) + (STL * 9.0) + (Team_Win_PCT * 20.0))
        """
        stl = float(season_stats.stl_per_game)
        blk = float(season_stats.blk_per_game)
        reb = float(season_stats.reb_per_game)
        # Assume defensive rebounds are ~75% of total rebounds if unseparated
        dreb = round(reb * 0.75, 1)

        stocks = round(stl + blk, 2)
        raw_defense_score = (dreb * 2.5) + (blk * 8.0) + (stl * 9.0) + (team_win_pct * 20.0)
        defense_score = min(100.0, max(0.0, round(raw_defense_score, 1)))

        dto = DefensiveFeaturesDTO(
            stocks_per_game=stocks,
            defensive_rebound_share=dreb,
            defensive_impact_score=defense_score,
        )
        return dto, defense_score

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
    ) -> tuple[PlayerFeatureVectorDTO, float, float]:
        """Produce full PlayerFeatureVectorDTO alongside raw offense/defense scores."""
        offense_dto, off_score = cls.extract_offensive_features(season_stats, advanced_stats)
        defense_dto, def_score = cls.extract_defensive_features(season_stats, team_win_pct)

        vector_dto = PlayerFeatureVectorDTO(
            player_id=player_id,
            player_name=player_name,
            season=season,
            position=position or "N/A",
            offense=offense_dto,
            defense=defense_dto,
            pace=pace,
            team_win_pct=team_win_pct,
        )
        return vector_dto, off_score, def_score
