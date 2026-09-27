"""Data Transfer Objects (DTO) and schemas for Player entities."""
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class PlayerBase(BaseModel):
    """Base schema for NBA Player data."""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="NBA Person ID")
    full_name: str = Field(..., description="Full name of the player")
    first_name: str = Field(..., description="First name of the player")
    last_name: str = Field(..., description="Last name of the player")
    is_active: bool = Field(default=False, description="Whether player is currently active in NBA")
    team_id: Optional[int] = Field(default=None, description="Current team ID if active")


class PlayerSearchResult(BaseModel):
    """Compact DTO representing player in search results."""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="NBA Person ID")
    full_name: str = Field(..., description="Full name of the player")
    is_active: bool = Field(..., description="Whether player is currently active")


class PlayerDetail(PlayerBase):
    """Detailed player schema including formatted display attributes."""

    @property
    def status_label(self) -> str:
        """Return human-readable status badge."""
        return "🟢 Активен (в ростере)" if self.is_active else "⚪ Завершил карьеру"
