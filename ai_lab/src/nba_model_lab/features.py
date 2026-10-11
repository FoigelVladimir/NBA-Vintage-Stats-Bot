"""Feature extraction and vector assembly for research models."""
from typing import Any, Optional

from nba_model_lab.contracts import OfficialMetricsDTO, PlayerFeatureVectorDTO


class ModelFeatureExtractor:
    """Feature assembly engine for machine learning modeling and vector representations."""

    @classmethod
    def assemble_vector(
        cls,
        player_id: int,
        player_name: str,
        season: str,
        position: str = "N/A",
        season_stats: Any = None,
        advanced_stats: Optional[Any] = None,
        pace: float = 100.0,
        team_win_pct: float = 0.500,
        official_metrics: Optional[OfficialMetricsDTO] = None,
        raw_box_score: Optional[dict[str, float]] = None,
        metrics: Optional[OfficialMetricsDTO] = None,
        team_pace: Optional[float] = None,
    ) -> PlayerFeatureVectorDTO:
        """Produce PlayerFeatureVectorDTO from explicit season inputs."""
        if raw_box_score is not None:
            raw = {k: float(v) for k, v in raw_box_score.items()}
        elif season_stats is not None:
            raw = {
                "PTS": float(getattr(season_stats, "pts_per_game", 0.0) or 0.0),
                "REB": float(getattr(season_stats, "reb_per_game", 0.0) or 0.0),
                "AST": float(getattr(season_stats, "ast_per_game", 0.0) or 0.0),
                "STL": float(getattr(season_stats, "stl_per_game", 0.0) or 0.0),
                "BLK": float(getattr(season_stats, "blk_per_game", 0.0) or 0.0),
                "FG_PCT": float(getattr(season_stats, "fg_pct", 0.0) or 0.0),
                "FT_PCT": float(getattr(season_stats, "ft_pct", 0.0) or 0.0),
            }
        else:
            raw = {}

        eff_pace = team_pace if team_pace is not None else pace
        team_context = {
            "Pace": float(eff_pace),
            "Win_PCT": float(team_win_pct),
        }

        resolved_metrics = metrics or official_metrics or OfficialMetricsDTO()

        return PlayerFeatureVectorDTO(
            player_id=player_id,
            player_name=player_name,
            season=season,
            position=position or "N/A",
            metrics=resolved_metrics,
            raw_box_score=raw,
            team_context=team_context,
        )
