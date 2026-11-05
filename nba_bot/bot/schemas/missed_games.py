"""Reviewed inputs and display values for season absences."""

from dataclasses import dataclass
from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, model_validator

SeasonPhase = Literal["regular", "playoffs"]
EvidenceReference = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


@dataclass(frozen=True)
class MissedGamesCount:
    count: int
    through: date


class ReviewedGameParticipation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    game_id: str = Field(pattern=r"^[0-9]{10}$")
    game_date: date
    team_id: int = Field(strict=True, gt=0)
    played: StrictBool | None


class ReviewedSeasonParticipation(BaseModel):
    """The reviewer attests roster membership and FINAL status for every game."""

    model_config = ConfigDict(extra="forbid")

    player_id: int = Field(strict=True)
    season: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}$")
    phase: SeasonPhase
    through: date
    complete: StrictBool
    roster_source: EvidenceReference
    schedule_source: EvidenceReference
    participation_source: EvidenceReference
    games: list[ReviewedGameParticipation]
    no_eligible_games_reason: EvidenceReference | None = None

    @model_validator(mode="after")
    def validate_season_evidence(self) -> Self:
        start_year = int(self.season[:4])
        end_year = start_year + 1
        if int(self.season[-2:]) != end_year % 100 or self.through.year < start_year:
            raise ValueError("invalid season or coverage date")
        if self.through > date.today():
            raise ValueError("coverage cannot extend into the future")
        if self.complete and not self.games and self.no_eligible_games_reason is None:
            raise ValueError("complete evidence with no games needs an explicit reason")
        prefix = ("002" if self.phase == "regular" else "004") + self.season[2:4]
        if len({game.game_id for game in self.games}) != len(self.games):
            raise ValueError("duplicate game in phase evidence")
        for game in self.games:
            if not game.game_id.startswith(prefix):
                raise ValueError("game ID does not match season and phase")
            if game.game_date.year not in (start_year, end_year) or game.game_date > self.through:
                raise ValueError("game date falls outside the reviewed coverage")
        return self

    @property
    def missed_games(self) -> int | None:
        if not self.complete or any(game.played is None for game in self.games):
            return None
        return sum(game.played is False for game in self.games)
