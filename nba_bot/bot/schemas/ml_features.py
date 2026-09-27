"""Data Transfer Objects for ML/LLM Feature Store and Inference Results."""
from pydantic import BaseModel, ConfigDict, Field


class OffensiveFeaturesDTO(BaseModel):
    """Immutable normalized offensive feature vector for ML/LLM pipelines."""
    model_config = ConfigDict(frozen=True)

    scoring_volume: float = Field(..., description="Points per game (PPG)")
    true_shooting_pct: float = Field(..., description="True Shooting Percentage (TS% as 0.0-1.0)")
    usage_rate: float = Field(..., description="Usage percentage estimate (USG% as 0.0-100.0)")
    playmaking_factor: float = Field(..., description="Assist-to-turnover playmaking metric: APG / (TOV + 0.1)")
    scoring_efficiency_score: float = Field(..., description="Normalized offensive rating score (0.0-100.0)")


class DefensiveFeaturesDTO(BaseModel):
    """Immutable normalized defensive feature vector for ML/LLM pipelines."""
    model_config = ConfigDict(frozen=True)

    stocks_per_game: float = Field(..., description="Combined steals and blocks per game (STL + BLK)")
    defensive_rebound_share: float = Field(..., description="Defensive rebounds per game (DREB / GP)")
    defensive_impact_score: float = Field(..., description="Normalized defensive rating score (0.0-100.0)")


class PlayerFeatureVectorDTO(BaseModel):
    """Structured feature vector ready for ML scoring model or LLM context embedding."""
    model_config = ConfigDict(frozen=True)

    player_id: int = Field(..., description="NBA Person ID")
    player_name: str = Field(..., description="Full player name")
    season: str = Field(..., description="Season label (e.g. 2023-24)")
    position: str = Field(default="N/A", description="Player primary position")
    offense: OffensiveFeaturesDTO = Field(..., description="Extracted offensive feature vector")
    defense: DefensiveFeaturesDTO = Field(..., description="Extracted defensive feature vector")
    pace: float = Field(default=100.0, description="Team estimated Pace factor")
    team_win_pct: float = Field(default=0.500, description="Team winning percentage (0.0-1.0)")


class MLInferenceResultDTO(BaseModel):
    """Normalized scoring output produced by baseline model or future neural network."""
    model_config = ConfigDict(frozen=True)

    overall_power_rating: float = Field(..., description="Composite power score (0.0-100.0)")
    offense_rating: float = Field(..., description="Isolated offense rating (0.0-100.0)")
    defense_rating: float = Field(..., description="Isolated defense rating (0.0-100.0)")
    archetype: str = Field(..., description="Categorized playstyle archetype (e.g. Elite Two-Way Guard)")
    analytical_conclusion: str = Field(..., description="Structured text verdict ready for LLM generation")
