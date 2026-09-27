"""Data Transfer Objects for Head-to-Head Player Comparison."""
from pydantic import BaseModel, ConfigDict, Field

from bot.schemas.ml_features import AIAnalyticsPayloadDTO, OfficialMetricsDTO


class PlayerCompareItemDTO(BaseModel):
    """Immutable data model representing a single player's season boxscore and official metrics."""
    model_config = ConfigDict(frozen=True)

    player_id: int
    player_name: str
    team_abbreviation: str
    position: str
    season: str
    pts: float
    reb: float
    ast: float
    stl: float
    blk: float
    tov: float
    fg_pct: float
    fg3_pct: float
    ft_pct: float
    official_metrics: OfficialMetricsDTO


class HeadToHeadCompareDTO(BaseModel):
    """Immutable compound data model for comparing two NBA players head-to-head with AI Lab stub."""
    model_config = ConfigDict(frozen=True)

    player_1: PlayerCompareItemDTO
    player_2: PlayerCompareItemDTO
    llm_ai_verdict: AIAnalyticsPayloadDTO
