"""Bounded, source-attested player games shared by ingestion and local reads."""

from datetime import date
import math
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from bot.schemas.stats import GameLogEntryDTO

Competition = Literal["Regular Season", "Playoffs", "Pre Season"]
GAME_STAT_FIELDS = (
    "pts",
    "reb",
    "ast",
    "stl",
    "blk",
    "fgm",
    "fga",
    "fg3m",
    "fg3a",
    "ftm",
    "fta",
    "seconds",
)
GAME_PREFIXES = {"Regular Season": "002", "Playoffs": "004", "Pre Season": "001"}


class PlayerGameRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    player_id: int = Field(gt=0)
    team_id: int = Field(gt=0)
    season: str = Field(pattern=r"^\d{4}-\d{2}$")
    competition: Competition
    entry: GameLogEntryDTO
    statistics: dict[str, int | float | None]

    @model_validator(mode="after")
    def validate_identity_and_statistics(self):
        if (
            self.competition != "Pre Season"
            and not 1610612737 <= self.team_id <= 1610612766
        ):
            raise ValueError("non-NBA team outside preseason")
        year = int(self.season[:4])
        if self.season[-2:] != f"{(year + 1) % 100:02d}":
            raise ValueError("invalid season interval")
        game_id = self.entry.game_id or ""
        if not re.fullmatch(r"\d{10}", game_id) or not game_id.startswith(
            GAME_PREFIXES[self.competition]
        ):
            raise ValueError("game identity does not match competition")
        if game_id[3:5] != self.season[2:4]:
            raise ValueError("game identity does not match season")
        day = date.fromisoformat(self.entry.game_date)
        if (day.year if day.month >= 7 else day.year - 1) != year:
            raise ValueError("game date does not match season")
        if (
            self.entry.season_id != self.season
            or self.entry.season_type != self.competition
        ):
            raise ValueError("game entry context mismatch")
        if set(self.statistics) != set(GAME_STAT_FIELDS):
            raise ValueError("incomplete statistics field contract")
        for field, value in self.statistics.items():
            if value is not None and (
                isinstance(value, bool) or not math.isfinite(value) or value < 0
            ):
                raise ValueError("invalid player statistics")
            if field != "seconds" and value is not None and int(value) != value:
                raise ValueError("fractional counting statistic")
        seconds = self.statistics["seconds"]
        if seconds is None or not 0 < seconds <= 100 * 60:
            raise ValueError("invalid played minutes")
        for made, attempted in (("fgm", "fga"), ("fg3m", "fg3a"), ("ftm", "fta")):
            if (
                self.statistics[made] is not None
                and self.statistics[attempted] is not None
            ):
                if self.statistics[made] > self.statistics[attempted]:
                    raise ValueError("made shots exceed attempts")
        return self


class PlayerGameBatch(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    season: str = Field(pattern=r"^\d{4}-\d{2}$")
    competition: Competition
    date_from: date
    date_to: date
    rows: list[PlayerGameRow] = Field(default_factory=list, max_length=5000)

    @model_validator(mode="after")
    def validate_window(self):
        if not 0 <= (self.date_to - self.date_from).days < 7:
            raise ValueError("game batch window must cover one to seven days")
        if self.season[-2:] != f"{(int(self.season[:4]) + 1) % 100:02d}":
            raise ValueError("invalid season interval")
        seen = set()
        for row in self.rows:
            if row.season != self.season or row.competition != self.competition:
                raise ValueError("batch game context mismatch")
            if (
                not self.date_from
                <= date.fromisoformat(row.entry.game_date)
                <= self.date_to
            ):
                raise ValueError("game outside requested date window")
            key = (row.player_id, row.entry.game_id)
            if key in seen:
                raise ValueError("duplicate player game identity")
            seen.add(key)
        return self
