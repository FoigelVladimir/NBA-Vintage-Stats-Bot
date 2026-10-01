"""Bitmask flags and composite masks defining NBA rule changes and metric tracking capabilities across eras."""
from enum import IntFlag


class EraRuleFlag(IntFlag):
    """Bitmask encoding structural gameplay rules and official statistical capabilities across NBA eras."""

    NONE = 0
    HAS_3PT_LINE = 1 << 0             # 3-point line introduced in 1979-80
    HAS_SHOT_CLOCK = 1 << 1           # 24-second shot clock introduced in 1954-55
    TRACKS_BLOCKS_STEALS = 1 << 2     # Steals & blocks officially recorded since 1973-74
    TRACKS_OFF_DEF_REBOUNDS = 1 << 3  # Offensive & defensive rebounds split since 1973-74
    TRACKS_TURNOVERS = 1 << 4         # Individual turnovers recorded since 1977-78
    REGULAR_SEASON_82_GAMES = 1 << 5  # Standard 82-game regular season schedule
    ZONE_DEFENSE_ALLOWED = 1 << 6     # Zone defense permitted / illegal defense lifted (2001-02)
    PLAY_IN_TOURNAMENT = 1 << 7       # Play-in tournament introduced in 2020-21
    IN_SEASON_TOURNAMENT = 1 << 8     # NBA Cup / Emirates NBA Cup introduced in 2023-24


# Composite era masks representing cumulative standard rules and tracking
ERA_PRE_SHOTCLOCK_MASK: EraRuleFlag = EraRuleFlag(0)
ERA_EARLY_MASK: EraRuleFlag = EraRuleFlag.HAS_SHOT_CLOCK
ERA_MERGER_MASK: EraRuleFlag = (
    EraRuleFlag.HAS_SHOT_CLOCK
    | EraRuleFlag.TRACKS_BLOCKS_STEALS
    | EraRuleFlag.TRACKS_OFF_DEF_REBOUNDS
    | EraRuleFlag.REGULAR_SEASON_82_GAMES
)
ERA_3PT_CLASSIC_MASK: EraRuleFlag = (
    ERA_MERGER_MASK
    | EraRuleFlag.TRACKS_TURNOVERS
    | EraRuleFlag.HAS_3PT_LINE
)
ERA_MODERN_MASK: EraRuleFlag = (
    ERA_3PT_CLASSIC_MASK
    | EraRuleFlag.ZONE_DEFENSE_ALLOWED
)
ERA_CONTEMPORARY_MASK: EraRuleFlag = (
    ERA_MODERN_MASK
    | EraRuleFlag.PLAY_IN_TOURNAMENT
    | EraRuleFlag.IN_SEASON_TOURNAMENT
)
