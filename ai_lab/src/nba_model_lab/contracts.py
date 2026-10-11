"""Data Transfer Objects for research models, feature vectors, and deterministic percentile ratings."""
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class OfficialMetricsDTO(BaseModel):
    """Immutable official league-recognized metrics based on NBA and Basketball-Reference standards."""
    model_config = ConfigDict(frozen=True)

    game_score: Optional[float] = Field(default=None, description="John Hollinger's Game Score productivity index")
    true_shooting_pct: Optional[float] = Field(default=None, description="True Shooting Percentage (TS%)")
    effective_fg_pct: Optional[float] = Field(default=None, description="Effective Field Goal Percentage (eFG%)")
    ast_to_tov_ratio: Optional[float] = Field(default=None, description="Assist-to-Turnover ratio")
    three_point_attempt_rate: Optional[float] = Field(default=None, description="3P Attempt Rate (3PAr: FG3A / FGA)")
    free_throw_attempt_rate: Optional[float] = Field(default=None, description="FT Attempt Rate (FTr: FTA / FGA)")
    stocks_per_game: Optional[float] = Field(default=None, description="Stocks per game (STL + BLK)")
    plus_minus_per_game: Optional[float] = Field(default=None, description="Average +/- per game")
    on_court_net_rating: Optional[float] = Field(default=None, description="Team Net Rating with player on court")
    off_court_net_rating: Optional[float] = Field(default=None, description="Team Net Rating with player off court")
    on_off_differential: Optional[float] = Field(default=None, description="On/Off Net Rating Differential (On - Off)")
    usage_pct: Optional[float] = Field(default=None, description="Usage Percentage (USG%)")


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


class SubMetricsDTO(BaseModel):
    """5 Core sub-metrics in sports scale 40–99."""
    model_config = ConfigDict(frozen=True)

    scoring: int = Field(ge=40, le=99, description="Scoring efficiency and volume rating")
    playmaking: int = Field(ge=40, le=99, description="Playmaking and ball security rating")
    defense: int = Field(ge=40, le=99, description="Defensive impact and discipline rating")
    rebounding: int = Field(ge=40, le=99, description="Rebounding productivity rating")
    impact: int = Field(ge=40, le=99, description="Overall game impact index")


class PlayerRatingDTO(BaseModel):
    """Complete era-adjusted player rating card DTO."""
    model_config = ConfigDict(frozen=True)

    player_id: int
    player_name: str
    season: str
    position: str
    overall: int = Field(ge=40, le=99, description="Positional weighted overall rating (40–99)")
    metrics: SubMetricsDTO
    era_badge: str  # '🏀 СОВРЕМ.' | '📼 КЛАССИКА' | '📻 РЕТРО'
    tier_label: str  # 'СУПЕРЗВЕЗДА' | 'ALL-STAR' | 'СТАРТЕР' | 'РОТАЦИЯ' | 'РЕЗЕРВ'
    games_played: int
    qualification_met: bool


class AwaitablePlayerRatingDTO(PlayerRatingDTO):
    """PlayerRatingDTO subclass that can be used directly or awaited seamlessly."""

    def __await__(self):
        async def _resolve():
            return self

        return _resolve().__await__()


DEFAULT_AI_TACTICAL_SUMMARY = (
    "🧠 МОДУЛЬ НЕЙРОСЕТЕВОЙ АНАЛИТИКИ (AI LAB)\n"
    "Инференс собственной LLM-модели находится на этапе обучения весов на датасетах NBA. "
    "Релиз запланирован в Спринте 6."
)


class AIAnalyticsPayloadDTO(BaseModel):
    """Payload model for the trained neural network / LLM inference module."""
    model_config = ConfigDict(frozen=True)

    player_id: int
    season: str
    is_ai_available: bool = True
    rating: Optional[PlayerRatingDTO] = None
    ai_power_rating: Optional[int] = None   # Duplicate rating.overall for backward compatibility
    ai_tactical_summary: str = DEFAULT_AI_TACTICAL_SUMMARY


class MLInferenceResultDTO(BaseModel):
    """Legacy inference DTO preserved for backward compatibility during transition."""
    model_config = ConfigDict(frozen=True)

    overall_power_rating: float = 0.0
    offense_rating: float = 0.0
    defense_rating: float = 0.0
    archetype: str = "Official NBA Profile"
    analytical_conclusion: str = "Официальные метрики рассчитаны по методике NBA."
