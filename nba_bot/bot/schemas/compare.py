from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

from bot.schemas.ml_features import AIAnalyticsPayloadDTO, OfficialMetricsDTO


class PlayerCompareItemDTO(BaseModel):
    """Immutable data model representing a single player's season/career boxscore and official metrics."""
    model_config = ConfigDict(frozen=True)

    player_id: int
    player_name: str
    team_abbreviation: str = "TOT"
    position: str = "N/A"
    season: str = "2024-25"
    pts: float = 0.0
    reb: float = 0.0
    ast: float = 0.0
    stl: float = 0.0
    blk: float = 0.0
    tov: float = 0.0
    fg_pct: float = 0.0
    fg3_pct: float = 0.0
    ft_pct: float = 0.0
    official_metrics: OfficialMetricsDTO = Field(default_factory=OfficialMetricsDTO)
    usage_pct: Optional[float] = None
    plus_minus: Optional[float] = None
    on_off_diff: Optional[float] = None
    career_gp: Optional[int] = None
    career_pts: Optional[int] = None
    career_reb: Optional[int] = None
    career_ast: Optional[int] = None


class HeadToHeadCompareDTO(BaseModel):
    """Immutable compound data model for comparing two NBA players head-to-head with AI Lab stub."""
    model_config = ConfigDict(frozen=True)

    player_1: PlayerCompareItemDTO
    player_2: PlayerCompareItemDTO
    llm_ai_verdict: AIAnalyticsPayloadDTO
    compare_mode: Literal["career", "season"] = "career"
