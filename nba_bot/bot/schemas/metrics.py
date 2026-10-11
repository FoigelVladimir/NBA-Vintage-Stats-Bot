"""Pydantic v2 data models for official league-recognized NBA metrics."""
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
