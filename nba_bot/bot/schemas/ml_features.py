"""Data Transfer Objects for Official NBA Metrics and AI/LLM Extension Points."""
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class OfficialMetricsDTO(BaseModel):
    """Immutable official league-recognized metrics based on NBA and Basketball-Reference standards."""
    model_config = ConfigDict(frozen=True)

    game_score: float = Field(..., description="John Hollinger's Game Score productivity index")
    true_shooting_pct: float = Field(..., description="True Shooting Percentage (TS%)")
    effective_fg_pct: float = Field(..., description="Effective Field Goal Percentage (eFG%)")
    ast_to_tov_ratio: float = Field(..., description="Assist-to-Turnover ratio")
    three_point_attempt_rate: float = Field(..., description="3P Attempt Rate (3PAr: FG3A / FGA)")
    free_throw_attempt_rate: float = Field(..., description="FT Attempt Rate (FTr: FTA / FGA)")
    stocks_per_game: float = Field(..., description="Stocks per game (STL + BLK)")


class PlayerFeatureVectorDTO(BaseModel):
    """Structured feature vector ready for future ML/LLM model inference and dataset preparation."""
    model_config = ConfigDict(frozen=True)

    player_id: int = Field(..., description="NBA Person ID")
    player_name: str = Field(..., description="Full player name")
    season: str = Field(..., description="Season label (e.g. 2024-25)")
    position: str = Field(default="N/A", description="Player primary position")
    metrics: OfficialMetricsDTO = Field(..., description="Computed official NBA metrics")
    raw_box_score: dict[str, float] = Field(
        ...,
        description="Raw average per game metrics (PTS, REB, AST, STL, BLK, FG%, FT%)"
    )
    team_context: dict[str, float | str] = Field(
        ...,
        description="Team environmental context (Pace, Win%)"
    )


class AIAnalyticsPayloadDTO(BaseModel):
    """Payload model for the future trained neural network / LLM inference module."""
    model_config = ConfigDict(frozen=True)

    player_id: int
    season: str
    is_ai_available: bool = False
    ai_power_rating: Optional[float] = None
    ai_tactical_summary: str = (
        "🧠 МОДУЛЬ НЕЙРОСЕТЕВОЙ АНАЛИТИКИ (AI LAB)\n"
        "Инференс собственной LLM-модели находится на этапе проектирования и сбора обучающего датасета. "
        "Разработка запланирована на следующий этап."
    )


# Legacy compatibility alias
class MLInferenceResultDTO(BaseModel):
    """Legacy inference DTO preserved for backward compatibility during transition."""
    model_config = ConfigDict(frozen=True)

    overall_power_rating: float = 0.0
    offense_rating: float = 0.0
    defense_rating: float = 0.0
    archetype: str = "Official NBA Profile"
    analytical_conclusion: str = "Официальные метрики рассчитаны по методике NBA."
