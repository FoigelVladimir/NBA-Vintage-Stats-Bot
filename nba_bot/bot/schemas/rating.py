"""Pydantic v2 DTOs for deterministic percentile-based player ratings."""
from pydantic import BaseModel, ConfigDict, Field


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
