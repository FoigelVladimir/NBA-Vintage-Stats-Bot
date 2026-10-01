"""Unit tests for Exhaustive Numerical Hardening and Ground-Truth Number Formatting.

Validates combinatorics of format_pct_val, format_plus_minus, column alignment preservation,
and safe schema handling for None, NaN, and Inf values across all analytical DTOs.
"""
import math
import re
from typing import Optional
import pytest

from bot.presentation.grid_formatter import (
    format_pct_val,
    format_plus_minus,
    pad_cell,
    render_table,
)
from bot.schemas.archive import AllStarPlayerPerformanceDTO
from bot.schemas.ml_features import OfficialMetricsDTO
from bot.schemas.stats import PlayerSeasonStatsDTO
from bot.schemas.team import TeamAdvancedStatsDTO, TeamStandingEntryDTO


# ------------------------------------------------------------------------------
# 1.A Combinatorics of format_pct_val
# ------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "raw_val,expected",
    [
        (0.0, " 0.0%"),
        (1.0, "100.0%"),
        (0.0001, " 0.0%"),
        (0.08, " 8.0%"),
        (0.0805, " 8.1%"),
        (0.401, "40.1%"),
        (0.4019, "40.2%"),
        (0.5, "50.0%"),
        (0.9999, "100.0%"),
        (1.50, "150.0%"),  # Boundary case for TS%
        (-0.05, "-5.0%"),
    ],
)
def test_format_pct_val_exhaustive_cases(raw_val: float, expected: str):
    """Test format_pct_val against all standard and edge-case ratios."""
    res = format_pct_val(raw_val)
    assert res == expected
    # Anti-American format verification: must never have bare leading dot like .401 or .08
    assert not re.search(r"(?<!\d)\.\d+", res), f"Result '{res}' contains bare decimal point without leading digit!"


def test_format_pct_val_none_and_custom_placeholder():
    """Verify None handling in format_pct_val with default and fixed-width placeholders."""
    # Default placeholder
    assert format_pct_val(None) == "—"
    # Fixed-width placeholder
    assert format_pct_val(None, placeholder=" — ") == " — "
    assert format_pct_val(None, placeholder="  N/A") == "  N/A"


@pytest.mark.parametrize("nan_inf_val", [float("nan"), float("inf"), float("-inf")])
def test_format_pct_val_nan_inf_safety(nan_inf_val: float):
    """Ensure NaN and Inf floats safely return placeholder without raising exceptions."""
    res = format_pct_val(nan_inf_val)
    assert res == "—"
    res_custom = format_pct_val(nan_inf_val, placeholder=" — ")
    assert res_custom == " — "


# ------------------------------------------------------------------------------
# 1.A Combinatorics of format_plus_minus
# ------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "raw_pm,expected",
    [
        (5.2, "+5.2"),
        (-3.1, "-3.1"),
        (0.0, "0.0"),
        (-0.0, "0.0"),
        (12.0, "+12.0"),
        (-0.4, "-0.4"),
        (0.0001, "+0.0"),
        (-0.0001, "-0.0"),
    ],
)
def test_format_plus_minus_exhaustive(raw_pm: float, expected: str):
    """Test format_plus_minus produces explicit signs and handles zero safely."""
    # If magnitude is less than 1e-9 it returns "0.0"
    res = format_plus_minus(raw_pm)
    if abs(raw_pm) < 1e-9:
        assert res == "0.0"
    else:
        assert res == expected


def test_format_plus_minus_none_nan_inf():
    """Verify None, NaN, and Inf inputs in format_plus_minus."""
    assert format_plus_minus(None) == "—"
    assert format_plus_minus(None, placeholder=" — ") == " — "
    assert format_plus_minus(float("nan")) == "—"
    assert format_plus_minus(float("inf")) == "—"
    assert format_plus_minus(float("-inf")) == "—"


# ------------------------------------------------------------------------------
# 1.B Padding and Column Alignment Preservation
# ------------------------------------------------------------------------------
def test_percentage_padding_preserves_column_alignment():
    """Verify that formatting percentages with pad_cell preserves exact column alignment."""
    # Column width 7
    width = 7
    samples = [0.0, 0.08, 0.401, 1.0, 1.50, -0.05, None]
    formatted_cells = [
        pad_cell(format_pct_val(v, placeholder=" — "), width, align="right")
        for v in samples
    ]

    for cell in formatted_cells:
        assert len(cell) == width, f"Cell '{cell}' length is not {width}"

    # Render as a test table to ensure no horizontal shifting between columns
    headers = ["ID", "PCT", "STATUS"]
    col_widths = [4, 7, 6]  # 4 + 1 + 7 + 1 + 6 = 19 <= 30
    rows = [
        ["1", formatted_cells[0], "OK"],
        ["2", formatted_cells[1], "OK"],
        ["3", formatted_cells[2], "OK"],
        ["4", formatted_cells[3], "OK"],
        ["5", formatted_cells[4], "OK"],
        ["6", formatted_cells[5], "OK"],
        ["7", formatted_cells[6], "OK"],
    ]
    rendered = render_table(headers, rows, col_widths, col_align=["left", "right", "left"])
    lines = rendered.split("\n")

    # Header, divider, and 7 data rows = 9 lines
    assert len(lines) == 9
    for i, line in enumerate(lines):
        assert len(line) == 19, f"Line {i} length mismatch: {len(line)} != 19"
        # Check that column 3 starts at exact index 13 across all data lines
        if i >= 2:
            assert line[13:15] == "OK", f"Column misaligned on row {i}: '{line}'"


# ------------------------------------------------------------------------------
# 1.C Schema and DTO Numeric Field Resilience (None, NaN, Inf)
# ------------------------------------------------------------------------------
def test_player_season_stats_dto_numeric_resilience():
    """Verify PlayerSeasonStatsDTO handles None, NaN, and Inf without validation exceptions."""
    # 1. All optional fields as None
    dto_none = PlayerSeasonStatsDTO(
        season="1950-51",
        gp=None,
        pts_per_game=None,
        ast_per_game=None,
        fg_pct=None,
        ft_pct=None,
        min_per_game=None,
        reb_per_game=None,
        plus_minus_per_game=None,
    )
    assert dto_none.pts_per_game is None
    assert dto_none.ast is None
    assert dto_none.fg_pct is None

    # 2. Float NaN and Inf
    dto_nan = PlayerSeasonStatsDTO(
        season="2024-25",
        pts_per_game=float("nan"),
        ast_per_game=float("inf"),
        fg_pct=float("-inf"),
    )
    assert math.isnan(dto_nan.pts_per_game)
    assert math.isinf(dto_nan.ast_per_game)
    assert math.isinf(dto_nan.fg_pct)

    # Safe JSON dump check
    dump_json = dto_nan.model_dump_json()
    assert isinstance(dump_json, str)


def test_official_metrics_dto_numeric_resilience():
    """Verify OfficialMetricsDTO handles None, NaN, and Inf across all 11 metrics."""
    # None
    m_none = OfficialMetricsDTO(
        game_score=None,
        true_shooting_pct=None,
        effective_fg_pct=None,
        ast_to_tov_ratio=None,
        three_point_attempt_rate=None,
        free_throw_attempt_rate=None,
        stocks_per_game=None,
        plus_minus_per_game=None,
        on_court_net_rating=None,
        off_court_net_rating=None,
        on_off_differential=None,
    )
    assert m_none.true_shooting_pct is None
    assert m_none.on_off_differential is None

    # NaN and Inf
    m_nan = OfficialMetricsDTO(
        game_score=float("nan"),
        true_shooting_pct=float("inf"),
        on_off_differential=float("-inf"),
    )
    assert math.isnan(m_nan.game_score)
    assert math.isinf(m_nan.true_shooting_pct)
    assert math.isinf(m_nan.on_off_differential)

    dump_json = m_nan.model_dump_json()
    assert isinstance(dump_json, str)


def test_team_standing_entry_dto_numeric_resilience():
    """Verify TeamStandingEntryDTO handles None, NaN, and Inf in wins, losses, win_pct."""
    entry_none = TeamStandingEntryDTO(
        team_id=1610612738,
        team_name="Boston Celtics",
        abbreviation="BOS",
        conference="East",
        rank=None,
        wins=None,
        losses=None,
        win_pct=None,
    )
    assert entry_none.wins is None
    assert entry_none.losses is None
    assert entry_none.win_pct is None

    entry_nan = TeamStandingEntryDTO(
        team_id=1610612738,
        team_name="Boston Celtics",
        abbreviation="BOS",
        conference="East",
        rank=1,
        wins=50,
        losses=20,
        win_pct=float("nan"),
    )
    assert math.isnan(entry_nan.win_pct)
    assert isinstance(entry_nan.model_dump_json(), str)


def test_team_advanced_stats_dto_numeric_resilience():
    """Verify TeamAdvancedStatsDTO handles None, NaN, and Inf safely."""
    adv_none = TeamAdvancedStatsDTO(
        team_id=1610612738,
        team_name="Boston Celtics",
        pace=None,
        ortg=None,
        drtg=None,
        net_rating=None,
        pace_rank=None,
        ortg_rank=None,
        drtg_rank=None,
        pts_per_game=None,
        opp_pts_per_game=None,
    )
    assert adv_none.pace is None
    assert adv_none.net_rating is None

    adv_nan = TeamAdvancedStatsDTO(
        team_id=1610612738,
        team_name="Boston Celtics",
        pace=float("nan"),
        ortg=float("inf"),
        drtg=float("-inf"),
    )
    assert math.isnan(adv_nan.pace)
    assert math.isinf(adv_nan.ortg)
    assert isinstance(adv_nan.model_dump_json(), str)


def test_all_star_player_performance_dto_numeric_resilience():
    """Verify AllStarPlayerPerformanceDTO handles None, NaN, and Inf safely."""
    perf_none = AllStarPlayerPerformanceDTO(
        player_id=893,
        full_name="Michael Jordan",
        team_name="Восток",
        pts=None,
        reb=None,
        ast=None,
        fg_pct=None,
        fg3_pct=None,
        ft_pct=None,
        plus_minus=None,
    )
    assert perf_none.points is None
    assert perf_none.rebounds is None
    assert perf_none.assists is None
    assert perf_none.fg_pct is None

    perf_nan = AllStarPlayerPerformanceDTO(
        player_id=893,
        full_name="Michael Jordan",
        team_name="Восток",
        pts=23,
        reb=6,
        ast=8,
        fg_pct=float("nan"),
        plus_minus=float("inf"),
    )
    assert math.isnan(perf_nan.fg_pct)
    assert math.isinf(perf_nan.plus_minus)
    assert isinstance(perf_nan.model_dump_json(), str)
