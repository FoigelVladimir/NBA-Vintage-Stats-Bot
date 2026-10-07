from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LeaderEntryDTO(BaseModel):
    model_config = ConfigDict(frozen=True)
    player_id: int = Field(gt=0)
    name: str = Field(min_length=1)
    games_played: int = Field(gt=0)
    value: float = Field(ge=0)


class LeagueLeadersDTO(BaseModel):
    model_config = ConfigDict(frozen=True)
    season: str
    qualification: Literal["nba_scope_s"] = "nba_scope_s"
    categories: dict[str, list[LeaderEntryDTO]]
    fetched_at: datetime | None = None
    snapshot_id: int | None = None
    is_stale: bool = False
