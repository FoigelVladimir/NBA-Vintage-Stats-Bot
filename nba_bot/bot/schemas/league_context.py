"""Pydantic v2 DTOs for NBA historical league context, averages, and era capabilities."""
from typing import Optional, Union
from pydantic import BaseModel, ConfigDict, Field

from bot.analytics.rules.era_flags import EraRuleFlag
from bot.analytics.rules.era_registry import EraRegistry, SeasonRuleSpec
from bot.analytics.rules.qualifier_rules import QualificationPolicy


class EraCapabilitiesDTO(BaseModel):
    """Immutable domain capabilities and rules for an NBA era/season."""

    model_config = ConfigDict(frozen=True)

    season: str = Field(..., description="NBA season identifier (e.g. '1998-99')")
    era_name: str = Field(..., description="Official era name (e.g. 'Three-Point Revolution')")
    rule_flags: int = Field(..., description="Bitmask of EraRuleFlag")
    shot_clock_sec: int = Field(..., description="Duration of shot clock in seconds (0 if none)")
    has_three_point: bool = Field(..., description="Whether 3-point line was present")
    has_blocks_steals: bool = Field(..., description="Whether blocks and steals were officially tracked")
    has_split_rebounds: bool = Field(..., description="Whether offensive/defensive rebounds were tracked separately")
    has_turnovers: bool = Field(..., description="Whether turnovers were officially tracked")
    total_games_scheduled: int = Field(..., description="Scheduled regular season games per team")
    min_games_for_qualification: int = Field(..., description="Minimum games played required to qualify for rate leaderboards")

    @classmethod
    def from_flags(
        cls,
        season: str,
        rule_flags: int,
        era_name: str = "",
        shot_clock_sec: int = 24,
        total_games_scheduled: int = 82,
        min_games_for_qualification: Optional[int] = None,
    ) -> "EraCapabilitiesDTO":
        """Factory method to construct EraCapabilitiesDTO from integer bitmask flags.

        Args:
            season: Season identifier.
            rule_flags: EraRuleFlag bitmask integer.
            era_name: Name of the era (falls back to EraRegistry if blank).
            shot_clock_sec: Shot clock duration (falls back to EraRegistry if blank era).
            total_games_scheduled: Scheduled games (falls back to EraRegistry if blank era).
            min_games_for_qualification: Precomputed qualification threshold, or dynamically computed if None.

        Returns:
            Instantiated and frozen EraCapabilitiesDTO.
        """
        flags = EraRuleFlag(rule_flags)
        has_3pt = bool(flags & EraRuleFlag.HAS_3PT_LINE)
        has_blocks_steals = bool(flags & EraRuleFlag.TRACKS_BLOCKS_STEALS)
        has_split_rebounds = bool(flags & EraRuleFlag.TRACKS_OFF_DEF_REBOUNDS)
        has_turnovers = bool(flags & EraRuleFlag.TRACKS_TURNOVERS)
        has_shot_clock = bool(flags & EraRuleFlag.HAS_SHOT_CLOCK)

        if not has_shot_clock:
            shot_clock_sec = 0

        if not era_name:
            spec = EraRegistry.get_rule_spec(season)
            era_name = spec.era_name
            shot_clock_sec = spec.shot_clock_sec
            total_games_scheduled = spec.total_scheduled_games

        if min_games_for_qualification is None:
            min_games_for_qualification = QualificationPolicy.min_games_for_qualification(total_games_scheduled)

        return cls(
            season=season,
            era_name=era_name,
            rule_flags=int(rule_flags),
            shot_clock_sec=shot_clock_sec,
            has_three_point=has_3pt,
            has_blocks_steals=has_blocks_steals,
            has_split_rebounds=has_split_rebounds,
            has_turnovers=has_turnovers,
            total_games_scheduled=total_games_scheduled,
            min_games_for_qualification=min_games_for_qualification,
        )

    @classmethod
    def from_spec(cls, spec: SeasonRuleSpec) -> "EraCapabilitiesDTO":
        """Factory method to construct EraCapabilitiesDTO from SeasonRuleSpec.

        Args:
            spec: SeasonRuleSpec from domain layer.

        Returns:
            Instantiated and frozen EraCapabilitiesDTO.
        """
        return cls.from_flags(
            season=spec.season,
            rule_flags=spec.rule_flags,
            era_name=spec.era_name,
            shot_clock_sec=spec.shot_clock_sec,
            total_games_scheduled=spec.total_scheduled_games,
            min_games_for_qualification=QualificationPolicy.min_games_for_qualification(spec.total_scheduled_games),
        )


class SeasonLeagueContextDTO(BaseModel):
    """Immutable data transfer object representing league context, rules, and averages for a season."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    season: str = Field(..., description="NBA season identifier (e.g. '1998-99', '2023-24')")
    pace: Optional[float] = Field(default=None, description="Average league pace (possessions per 48 min)")
    ortg: Optional[float] = Field(default=None, description="Average league offensive rating (pts per 100 poss)")
    drtg: Optional[float] = Field(default=None, description="Average league defensive rating (pts allowed per 100 poss)")
    lg_pts: float = Field(..., description="Average points per game per team across the league")
    lg_ts_pct: Optional[float] = Field(default=None, description="Average league True Shooting Percentage")
    lg_efg_pct: Optional[float] = Field(default=None, description="Average league Effective Field Goal Percentage")
    lg_3par: Optional[float] = Field(default=None, description="Average league 3-Point Attempt Rate (3PAr)")
    lg_ftr: Optional[float] = Field(default=None, description="Average league Free Throw Attempt Rate (FTr)")
    era_capabilities: EraCapabilitiesDTO = Field(..., description="Decoded statistical tracking capabilities and era rules")
    advanced_payload: Optional[dict[str, Union[float, int, str, bool, None]]] = Field(
        default=None, description="Flexible container for extended league metrics without schema changes"
    )
