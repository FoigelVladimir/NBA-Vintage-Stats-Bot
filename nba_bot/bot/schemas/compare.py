from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

from bot.schemas.ml_features import AIAnalyticsPayloadDTO, OfficialMetricsDTO


class PlayerCompareItemDTO(BaseModel):
    """Immutable data model representing a single player's season/career boxscore and official metrics."""
    model_config = ConfigDict(frozen=True)
    season_position: Optional[str] = None
    benchmarks: dict[str, dict[str, Optional[float]]] = Field(default_factory=dict)

    player_id: int
    player_name: str
    team_abbreviation: str = "TOT"
    position: str = "N/A"
    season: str = "2024-25"
    pts: Optional[float] = None
    reb: Optional[float] = None
    ast: Optional[float] = None
    stl: Optional[float] = None
    blk: Optional[float] = None
    tov: Optional[float] = None
    fg_pct: Optional[float] = None
    fg3_pct: Optional[float] = None
    ft_pct: Optional[float] = None
    official_metrics: OfficialMetricsDTO = Field(default_factory=OfficialMetricsDTO)
    usage_pct: Optional[float] = None
    plus_minus: Optional[float] = None
    on_off_diff: Optional[float] = None
    impact_coverage_note: Optional[str] = None
    impact_complete: Optional[bool] = None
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
