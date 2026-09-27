"""Data Transfer Objects (DTO) and schemas for Team entities."""
from pydantic import BaseModel, ConfigDict, Field


class TeamSchema(BaseModel):
    """Schema representing an NBA team."""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="NBA Team ID")
    full_name: str = Field(..., description="Full team name (e.g. Los Angeles Lakers)")
    abbreviation: str = Field(..., description="Tri-code abbreviation (e.g. LAL)")
    conference: str = Field(..., description="NBA Conference (East / West)")
    division: str = Field(..., description="NBA Division name")
