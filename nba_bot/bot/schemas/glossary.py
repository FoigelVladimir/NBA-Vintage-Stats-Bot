"""Data Transfer Objects for the NBA Metrics Knowledge Hub and Glossary."""
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class MetricExplanationDTO(BaseModel):
    """Knowledge base explanation model for an official basketball metric."""
    model_config = ConfigDict(frozen=True)

    code: str = Field(..., description="Short metric identifier (e.g. 'TS%', 'GmSc')")
    title: str = Field(..., description="Full official title of the metric")
    formula: str = Field(..., description="Mathematical calculation formula or methodology")
    benchmark: str = Field(..., description="League reference benchmarks and performance tiers")
    short_desc: str = Field(..., description="Clear, intuitive explanation of the metric's purpose")
    era_note: Optional[str] = Field(
        default=None,
        description="Historical availability and era context notes (e.g. tracked since 1979)"
    )
