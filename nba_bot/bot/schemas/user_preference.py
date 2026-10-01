"""Schemas for user preferences, favorite teams, and settings."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class UserPreferenceDTO(BaseModel):
    """User personalization and favorite team preference data container."""
    model_config = ConfigDict(frozen=True)

    user_id: int
    favorite_team_id: Optional[int] = None
    tz_offset_hours: int = 3
    updated_at: Optional[datetime] = None
