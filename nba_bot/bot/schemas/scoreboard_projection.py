"""Score-only read models; these never stand in for complete box-score evidence."""
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class TeamScoreProjection(BaseModel):
    model_config = ConfigDict(frozen=True)
    team_id: int
    total_score: int
    periods: tuple[int, ...] = ()
    ot: tuple[int, ...] = ()


class GameScoreProjection(BaseModel):
    model_config = ConfigDict(frozen=True)
    game_id: str
    game_date: str
    status: Literal["scheduled", "live", "final"]
    game_clock: str | None = None
    home_team: TeamScoreProjection
    away_team: TeamScoreProjection


@dataclass(frozen=True)
class GameScoreObservation:
    score: GameScoreProjection
    snapshot_id: int
    source_sha256: str
    fetched_at: datetime
    fresh_until: datetime | None
