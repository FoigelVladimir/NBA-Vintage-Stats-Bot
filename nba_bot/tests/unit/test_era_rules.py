"""Unit tests for historical NBA era rules, bitmasks, qualification policies, and league context DTOs."""
import pytest
from pydantic import ValidationError

from bot.analytics.rules.era_flags import (
    EraRuleFlag,
    ERA_PRE_SHOTCLOCK_MASK,
    ERA_EARLY_MASK,
    ERA_MERGER_MASK,
    ERA_3PT_CLASSIC_MASK,
    ERA_MODERN_MASK,
    ERA_CONTEMPORARY_MASK,
)
from bot.analytics.rules.era_registry import EraRegistry
from bot.analytics.rules.qualifier_rules import QualificationPolicy
from bot.schemas.league_context import EraCapabilitiesDTO, SeasonLeagueContextDTO


def test_era_rule_flags_bitwise_operations() -> None:
    """Verify bitwise operations and isolation of historical rule flags."""
    flags = EraRuleFlag.HAS_3PT_LINE | EraRuleFlag.TRACKS_TURNOVERS

    assert bool(flags & EraRuleFlag.HAS_3PT_LINE) is True
    assert bool(flags & EraRuleFlag.TRACKS_TURNOVERS) is True
    assert bool(flags & EraRuleFlag.TRACKS_BLOCKS_STEALS) is False
    assert bool(flags & EraRuleFlag.HAS_SHOT_CLOCK) is False


def test_composite_era_masks_progression() -> None:
    """Verify composite era masks accurately represent chronological rule evolutions."""
    # Pre-shot clock has no shot clock
    assert bool(ERA_PRE_SHOTCLOCK_MASK & EraRuleFlag.HAS_SHOT_CLOCK) is False

    # Early era introduces shot clock
    assert bool(ERA_EARLY_MASK & EraRuleFlag.HAS_SHOT_CLOCK) is True
    assert bool(ERA_EARLY_MASK & EraRuleFlag.TRACKS_BLOCKS_STEALS) is False

    # Merger era introduces blocks/steals and split rebounds
    assert bool(ERA_MERGER_MASK & EraRuleFlag.TRACKS_BLOCKS_STEALS) is True
    assert bool(ERA_MERGER_MASK & EraRuleFlag.TRACKS_OFF_DEF_REBOUNDS) is True
    assert bool(ERA_MERGER_MASK & EraRuleFlag.HAS_3PT_LINE) is False

    # 3PT classic introduces 3PT line and turnovers
    assert bool(ERA_3PT_CLASSIC_MASK & EraRuleFlag.HAS_3PT_LINE) is True
    assert bool(ERA_3PT_CLASSIC_MASK & EraRuleFlag.TRACKS_TURNOVERS) is True
    assert bool(ERA_3PT_CLASSIC_MASK & EraRuleFlag.ZONE_DEFENSE_ALLOWED) is False

    # Modern era introduces zone defense
    assert bool(ERA_MODERN_MASK & EraRuleFlag.ZONE_DEFENSE_ALLOWED) is True

    # Contemporary introduces play-in and in-season tournament
    assert bool(ERA_CONTEMPORARY_MASK & EraRuleFlag.PLAY_IN_TOURNAMENT) is True
    assert bool(ERA_CONTEMPORARY_MASK & EraRuleFlag.IN_SEASON_TOURNAMENT) is True


def test_era_registry_season_1948_49() -> None:
    """Verify 1948-49 pre-shot clock era specification."""
    spec = EraRegistry.get_rule_spec("1948-49")
    assert spec.season == "1948-49"
    assert "Pioneer" in spec.era_name
    assert spec.shot_clock_sec == 0
    assert spec.three_point_line is False
    assert spec.blocks_steals_tracked is False
    assert spec.rebounds_split_tracked is False
    assert spec.turnovers_tracked is False
    assert spec.total_scheduled_games == 60


def test_era_registry_season_1961_62() -> None:
    """Verify 1961-62 classic era specification (shot clock present, no 3PT)."""
    spec = EraRegistry.get_rule_spec("1961-62")
    assert spec.season == "1961-62"
    assert "Early Shot Clock" in spec.era_name
    assert spec.shot_clock_sec == 24
    assert spec.three_point_line is False
    assert spec.blocks_steals_tracked is False
    assert spec.total_scheduled_games == 80


def test_era_registry_season_1975_76() -> None:
    """Verify 1975-76 merger era specification (stocks & split rebounds tracked, pre-3PT)."""
    spec = EraRegistry.get_rule_spec("1975-76")
    assert spec.season == "1975-76"
    assert spec.shot_clock_sec == 24
    assert spec.blocks_steals_tracked is True
    assert spec.rebounds_split_tracked is True
    assert spec.three_point_line is False
    assert spec.total_scheduled_games == 82


def test_era_registry_season_1985_86() -> None:
    """Verify 1985-86 modern 3-point classic era specification."""
    spec = EraRegistry.get_rule_spec("1985-86")
    assert spec.season == "1985-86"
    assert spec.shot_clock_sec == 24
    assert spec.three_point_line is True
    assert spec.turnovers_tracked is True
    assert spec.blocks_steals_tracked is True
    assert spec.total_scheduled_games == 82


def test_era_registry_season_1998_99_lockout() -> None:
    """Verify 1998-99 lockout season specification with 50 scheduled games."""
    spec = EraRegistry.get_rule_spec("1998-99")
    assert spec.season == "1998-99"
    assert spec.total_scheduled_games == 50
    assert spec.three_point_line is True
    assert spec.shot_clock_sec == 24


def test_era_registry_season_2011_12_lockout() -> None:
    """Verify 2011-12 lockout season specification with 66 scheduled games."""
    spec = EraRegistry.get_rule_spec("2011-12")
    assert spec.season == "2011-12"
    assert spec.total_scheduled_games == 66
    assert spec.three_point_line is True


def test_era_registry_pandemic_shortened_seasons() -> None:
    """Verify COVID pandemic shortened seasons (2019-20 and 2020-21 with 72 games)."""
    spec_19 = EraRegistry.get_rule_spec("2019-20")
    spec_20 = EraRegistry.get_rule_spec("2020-21")

    assert spec_19.total_scheduled_games == 72
    assert spec_20.total_scheduled_games == 72
    assert spec_19.three_point_line is True
    assert spec_20.three_point_line is True


def test_era_registry_season_2023_24_contemporary() -> None:
    """Verify 2023-24 contemporary season with in-season tournament rule flag."""
    spec = EraRegistry.get_rule_spec("2023-24")
    assert spec.season == "2023-24"
    assert spec.total_scheduled_games == 82
    assert bool(spec.rule_flags & EraRuleFlag.IN_SEASON_TOURNAMENT) is True
    assert bool(spec.rule_flags & EraRuleFlag.PLAY_IN_TOURNAMENT) is True


def test_era_registry_default_fallback_future_season() -> None:
    """Verify future seasons safely fall back to 82 games and modern contemporary rules."""
    spec = EraRegistry.get_rule_spec("2029-30")
    assert spec.season == "2029-30"
    assert spec.total_scheduled_games == 82
    assert spec.shot_clock_sec == 24
    assert spec.three_point_line is True
    assert spec.blocks_steals_tracked is True


def test_era_registry_validate_metrics_availability() -> None:
    """Verify dictionary validation of metric availability across eras."""
    val_48 = EraRegistry.validate_metrics_availability("1948-49")
    assert val_48["three_point"] is False
    assert val_48["blocks_steals"] is False
    assert val_48["turnovers"] is False
    assert val_48["shot_clock"] is False

    val_23 = EraRegistry.validate_metrics_availability("2023-24")
    assert val_23["three_point"] is True
    assert val_23["blocks_steals"] is True
    assert val_23["turnovers"] is True
    assert val_23["split_rebounds"] is True
    assert val_23["shot_clock"] is True


def test_qualification_policy_thresholds() -> None:
    """Verify dynamic 70% threshold calculation for statistical qualification."""
    # 82 * 0.70 = 57.4 -> 58
    assert QualificationPolicy.min_games_for_qualification(82) == 58
    # 50 * 0.70 = 35.0 -> 35
    assert QualificationPolicy.min_games_for_qualification(50) == 35
    # 66 * 0.70 = 46.2 -> 47
    assert QualificationPolicy.min_games_for_qualification(66) == 47
    # 72 * 0.70 = 50.4 -> 51
    assert QualificationPolicy.min_games_for_qualification(72) == 51

    # Leaderboard qualification check
    assert QualificationPolicy.qualifies_for_leaderboard(58, 82) is True
    assert QualificationPolicy.qualifies_for_leaderboard(57, 82) is False
    assert QualificationPolicy.qualifies_for_leaderboard(35, 50) is True
    assert QualificationPolicy.qualifies_for_leaderboard(34, 50) is False


def test_era_capabilities_dto_factory_and_immutability() -> None:
    """Verify EraCapabilitiesDTO factory methods and frozen immutability."""
    dto = EraCapabilitiesDTO.from_flags(
        season="1998-99",
        rule_flags=int(EraRuleFlag.HAS_3PT_LINE | EraRuleFlag.TRACKS_TURNOVERS),
        era_name="Lockout Era",
        total_games_scheduled=50,
    )
    assert dto.season == "1998-99"
    assert dto.era_name == "Lockout Era"
    assert dto.has_three_point is True
    assert dto.has_turnovers is True
    assert dto.has_blocks_steals is False
    assert dto.min_games_for_qualification == 35

    with pytest.raises(ValidationError):
        dto.has_three_point = False  # type: ignore[misc]


def test_season_league_context_dto_immutability_and_serialization() -> None:
    """Verify SeasonLeagueContextDTO immutability and JSON payload serialization."""
    spec = EraRegistry.get_rule_spec("2023-24")
    cap = EraCapabilitiesDTO.from_spec(spec)
    dto = SeasonLeagueContextDTO(
        season="2023-24",
        pace=98.5,
        ortg=115.3,
        drtg=115.3,
        lg_pts=114.2,
        lg_ts_pct=0.580,
        lg_efg_pct=0.547,
        lg_3par=0.392,
        lg_ftr=0.244,
        era_capabilities=cap,
        advanced_payload={"dreb_pct": 0.764, "oreb_pct": 0.236},
    )

    assert dto.season == "2023-24"
    assert dto.pace == 98.5
    assert dto.era_capabilities.min_games_for_qualification == 58
    assert dto.advanced_payload is not None
    assert dto.advanced_payload.get("dreb_pct") == 0.764

    # Frozen immutability check
    with pytest.raises(ValidationError):
        dto.lg_pts = 120.0  # type: ignore[misc]

    # Dump verification
    dumped = dto.model_dump()
    assert dumped["season"] == "2023-24"
    assert dumped["era_capabilities"]["has_three_point"] is True


def test_era_registry_all_80_seasons_integrity() -> None:
    """Verify all 80 historical seasons (1946–2026) produce valid rule specifications."""
    for start_year in range(1946, 2026):
        end_year_short = (start_year + 1) % 100
        season = f"{start_year}-{end_year_short:02d}"
        spec = EraRegistry.get_rule_spec(season)
        assert spec.season == season
        assert spec.total_scheduled_games > 0
        assert spec.shot_clock_sec in (0, 24)
        assert isinstance(spec.era_name, str) and len(spec.era_name) > 0
