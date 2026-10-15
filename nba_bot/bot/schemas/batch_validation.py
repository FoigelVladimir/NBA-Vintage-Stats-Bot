"""Local evidence and decisions for one bounded player-game window."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from bot.schemas.scoreboard import GameBoxScoreDTO, GameScoreEntryDTO
from bot.schemas.stats import GameLogEntryDTO


class SnapshotReference(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_id: int = Field(gt=0)
    data_key: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class BatchKnownPlayer(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    player_id: int
    entry: GameLogEntryDTO


class BatchGameReference(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    day: date
    game: GameScoreEntryDTO
    score_confirmed: bool
    final_box: GameBoxScoreDTO | None = None
    references: tuple[SnapshotReference, ...] = ()
    previous_players: tuple[BatchKnownPlayer, ...] = ()


class BatchDayReference(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    day: date
    complete: bool
    games: tuple[BatchGameReference, ...] = ()
    reference: SnapshotReference | None = None


class BatchGameDecision(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    game_id: str
    status: Literal["confirmed", "conflict", "incomplete", "unconfirmed"]
    reason: str
    resolved_by_final: bool = False


class BatchValidationReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    version: Literal[1] = 1
    checked_at: datetime
    complete: bool
    unconfirmed_days: tuple[date, ...]
    decisions: tuple[BatchGameDecision, ...]
    references: tuple[SnapshotReference, ...]

    @property
    def admitted_game_ids(self) -> frozenset[str]:
        return frozenset(
            item.game_id
            for item in self.decisions
            if item.status == "confirmed" and not item.resolved_by_final
        )

    def __bool__(self) -> bool:
        return self.complete
