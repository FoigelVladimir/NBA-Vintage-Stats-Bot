"""Centralized static registry of NBA historical eras covering 80 seasons (1946–2026)."""
from dataclasses import dataclass
from typing import Final, Optional

from bot.analytics.rules.era_flags import (
    EraRuleFlag,
    ERA_PRE_SHOTCLOCK_MASK,
    ERA_EARLY_MASK,
    ERA_MERGER_MASK,
    ERA_3PT_CLASSIC_MASK,
    ERA_MODERN_MASK,
    ERA_CONTEMPORARY_MASK,
)


@dataclass(frozen=True, slots=True)
class SeasonRuleSpec:
    """Immutable domain specification of NBA rules and tracking standards for a specific season."""

    season: str
    era_name: str
    rule_flags: int
    shot_clock_sec: int
    three_point_line: bool
    blocks_steals_tracked: bool
    rebounds_split_tracked: bool
    turnovers_tracked: bool
    total_scheduled_games: int


class EraRegistry:
    """Deterministic, zero-I/O domain registry resolving historical NBA regulations and tracking capabilities."""

    @staticmethod
    def parse_start_year(season: str) -> int:
        """Extract starting calendar year from season identifier (e.g. '1998-99' -> 1998)."""
        clean = season.strip()
        if "-" in clean:
            part = clean.split("-")[0]
            if part.isdigit():
                return int(part)
        elif clean.isdigit():
            return int(clean)
        return 2024

    @classmethod
    def get_rule_spec(cls, season: str) -> SeasonRuleSpec:
        """Resolve complete historical rule specification for a given season.

        Args:
            season: Season identifier, e.g. '1961-62', '1998-99', '2023-24'.

        Returns:
            Immutable SeasonRuleSpec with all gameplay parameters and scheduled games.
        """
        year = cls.parse_start_year(season)

        # 1. Total scheduled regular season games (accounting for lockouts & pandemics)
        if season in ("1998-99", "1998"):
            scheduled_games = 50
        elif season in ("2011-12", "2011"):
            scheduled_games = 66
        elif season in ("2019-20", "2019"):
            scheduled_games = 72
        elif season in ("2020-21", "2020"):
            scheduled_games = 72
        elif season in ("1946-47", "1946"):
            scheduled_games = 60
        elif season in ("1947-48", "1947"):
            scheduled_games = 48
        elif season in ("1948-49", "1948"):
            scheduled_games = 60
        elif season in ("1949-50", "1949"):
            scheduled_games = 68
        elif season in ("1950-51", "1951-52"):
            scheduled_games = 66
        elif season in ("1952-53",):
            scheduled_games = 70
        elif year < 1960:
            scheduled_games = 72
        elif season in ("1960-61",):
            scheduled_games = 79
        elif year < 1966:
            scheduled_games = 80
        elif year < 1967:
            scheduled_games = 81
        else:
            scheduled_games = 82

        # 2. Rule flags and era metadata
        if year < 1954:
            era_name = "Pioneer / Pre-Shot Clock Era"
            flags = EraRuleFlag.NONE
            shot_clock = 0
            has_3pt = False
            has_stocks = False
            has_split_reb = False
            has_tov = False
        elif year < 1973:
            era_name = "Early Shot Clock Era"
            flags = EraRuleFlag.HAS_SHOT_CLOCK
            if scheduled_games == 82:
                flags |= EraRuleFlag.REGULAR_SEASON_82_GAMES
            shot_clock = 24
            has_3pt = False
            has_stocks = False
            has_split_reb = False
            has_tov = False
        elif year < 1977:
            era_name = "ABA-NBA Merger & Defensive Metrics Era"
            flags = (
                EraRuleFlag.HAS_SHOT_CLOCK
                | EraRuleFlag.TRACKS_BLOCKS_STEALS
                | EraRuleFlag.TRACKS_OFF_DEF_REBOUNDS
            )
            if scheduled_games == 82:
                flags |= EraRuleFlag.REGULAR_SEASON_82_GAMES
            shot_clock = 24
            has_3pt = False
            has_stocks = True
            has_split_reb = True
            has_tov = False
        elif year < 1979:
            era_name = "Late 70s Transition Era"
            flags = (
                EraRuleFlag.HAS_SHOT_CLOCK
                | EraRuleFlag.TRACKS_BLOCKS_STEALS
                | EraRuleFlag.TRACKS_OFF_DEF_REBOUNDS
                | EraRuleFlag.TRACKS_TURNOVERS
                | EraRuleFlag.REGULAR_SEASON_82_GAMES
            )
            shot_clock = 24
            has_3pt = False
            has_stocks = True
            has_split_reb = True
            has_tov = True
        elif year < 2001:
            era_name = "Classic Three-Point & Isolation Era"
            flags = (
                EraRuleFlag.HAS_SHOT_CLOCK
                | EraRuleFlag.TRACKS_BLOCKS_STEALS
                | EraRuleFlag.TRACKS_OFF_DEF_REBOUNDS
                | EraRuleFlag.TRACKS_TURNOVERS
                | EraRuleFlag.HAS_3PT_LINE
            )
            if scheduled_games == 82:
                flags |= EraRuleFlag.REGULAR_SEASON_82_GAMES
            shot_clock = 24
            has_3pt = True
            has_stocks = True
            has_split_reb = True
            has_tov = True
        elif year < 2020:
            era_name = "Modern Space-and-Pace Era"
            flags = (
                EraRuleFlag.HAS_SHOT_CLOCK
                | EraRuleFlag.TRACKS_BLOCKS_STEALS
                | EraRuleFlag.TRACKS_OFF_DEF_REBOUNDS
                | EraRuleFlag.TRACKS_TURNOVERS
                | EraRuleFlag.HAS_3PT_LINE
                | EraRuleFlag.ZONE_DEFENSE_ALLOWED
            )
            if scheduled_games == 82:
                flags |= EraRuleFlag.REGULAR_SEASON_82_GAMES
            shot_clock = 24
            has_3pt = True
            has_stocks = True
            has_split_reb = True
            has_tov = True
        elif year < 2023:
            era_name = "Play-In & Pandemic Era"
            flags = (
                EraRuleFlag.HAS_SHOT_CLOCK
                | EraRuleFlag.TRACKS_BLOCKS_STEALS
                | EraRuleFlag.TRACKS_OFF_DEF_REBOUNDS
                | EraRuleFlag.TRACKS_TURNOVERS
                | EraRuleFlag.HAS_3PT_LINE
                | EraRuleFlag.ZONE_DEFENSE_ALLOWED
                | EraRuleFlag.PLAY_IN_TOURNAMENT
            )
            if scheduled_games == 82:
                flags |= EraRuleFlag.REGULAR_SEASON_82_GAMES
            shot_clock = 24
            has_3pt = True
            has_stocks = True
            has_split_reb = True
            has_tov = True
        else:
            # 2023-24 and beyond
            era_name = "Contemporary Tournament Era"
            flags = (
                EraRuleFlag.HAS_SHOT_CLOCK
                | EraRuleFlag.TRACKS_BLOCKS_STEALS
                | EraRuleFlag.TRACKS_OFF_DEF_REBOUNDS
                | EraRuleFlag.TRACKS_TURNOVERS
                | EraRuleFlag.HAS_3PT_LINE
                | EraRuleFlag.ZONE_DEFENSE_ALLOWED
                | EraRuleFlag.PLAY_IN_TOURNAMENT
                | EraRuleFlag.IN_SEASON_TOURNAMENT
                | EraRuleFlag.REGULAR_SEASON_82_GAMES
            )
            shot_clock = 24
            has_3pt = True
            has_stocks = True
            has_split_reb = True
            has_tov = True

        return SeasonRuleSpec(
            season=season,
            era_name=era_name,
            rule_flags=int(flags),
            shot_clock_sec=shot_clock,
            three_point_line=has_3pt,
            blocks_steals_tracked=has_stocks,
            rebounds_split_tracked=has_split_reb,
            turnovers_tracked=has_tov,
            total_scheduled_games=scheduled_games,
        )

    @classmethod
    def validate_metrics_availability(cls, season: str) -> dict[str, bool]:
        """Verify availability of key statistical metrics and formulas for a season.

        Returns:
            Dictionary with booleans:
                has_3pt: whether 3PM/3PA/3P% existed
                has_stocks: whether STL/BLK existed
                has_split_rebounds: whether OREB/DREB were separated
                has_tov: whether TOV was tracked
                has_game_score: whether Hollinger Game Score can be calculated
                has_ts_pct: whether True Shooting Percentage can be calculated (requires PTS, FGA, FTA)
        """
        spec = cls.get_rule_spec(season)
        year = cls.parse_start_year(season)

        # Hollinger Game Score strictly requires PTS, FGM, FGA, FTM, FTA, OREB, DREB, AST, STL, BLK, PF, TOV
        has_game_score = spec.blocks_steals_tracked and spec.rebounds_split_tracked and spec.turnovers_tracked

        # TS% requires PTS, FGA, FTA (available across all seasons)
        has_ts_pct = True

        return {
            "has_3pt": spec.three_point_line,
            "three_point": spec.three_point_line,
            "has_stocks": spec.blocks_steals_tracked,
            "blocks_steals": spec.blocks_steals_tracked,
            "has_split_rebounds": spec.rebounds_split_tracked,
            "split_rebounds": spec.rebounds_split_tracked,
            "has_tov": spec.turnovers_tracked,
            "turnovers": spec.turnovers_tracked,
            "shot_clock": spec.shot_clock_sec > 0,
            "has_game_score": has_game_score,
            "has_ts_pct": has_ts_pct,
        }
