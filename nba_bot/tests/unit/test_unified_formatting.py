"""Unit tests for Unified Percentage Formatting, Plus-Minus, and Traded Team Labels."""
import pytest
from bot.presentation.grid_formatter import (
    format_pct_val,
    format_plus_minus,
    format_traded_team_label,
)


def test_format_pct_val_standard_and_edge_cases():
    """Verify that percentage formatting complies strictly with standard 'XX.X%' with proper alignment."""
    # Standard 3-decimal ratio
    assert format_pct_val(0.401) == "40.1%"
    # 2-decimal ratio (needs leading space for single digit percentage 8.0%)
    assert format_pct_val(0.08) == " 8.0%"
    # Full 100%
    assert format_pct_val(1.0) == "100.0%"
    # None returns em-dash
    assert format_pct_val(None) == "—"
    # Specific float from requirements
    assert format_pct_val(0.732) == "73.2%"
    # Rounding from 4 decimals
    assert format_pct_val(0.4012) == "40.1%"
    # Zero percentage
    assert format_pct_val(0.0) == " 0.0%"


def test_format_pct_val_pre_scaled_input():
    """Verify that format_pct_val handles already scaled percentages (e.g. 58.5) safely."""
    assert format_pct_val(58.5) == "58.5%"
    assert format_pct_val(8.2) == " 8.2%"


def test_format_plus_minus_signs_and_none():
    """Verify that Plus-Minus explicit sign formatting handles positive, negative, zero, and None."""
    assert format_plus_minus(5.2) == "+5.2"
    assert format_plus_minus(-3.1) == "-3.1"
    assert format_plus_minus(0.0) == "0.0"
    assert format_plus_minus(None) == "—"
    assert format_plus_minus(12.0) == "+12.0"
    assert format_plus_minus(-0.4) == "-0.4"


def test_format_traded_team_label():
    """Verify traded team label formatting fits within telegram constraints."""
    assert format_traded_team_label("TOT", ["BKN", "PHX"]) == "TOT (BKN/PHX)"
    assert format_traded_team_label("LAL", []) == "LAL"
    assert format_traded_team_label("BOS", None) == "BOS"
    assert format_traded_team_label("TOT", None) == "TOT"

    # Multi-team trade (e.g. 3 teams)
    three_teams = format_traded_team_label("TOT", ["TOR", "IND", "NYK"])
    assert three_teams == "TOT (TOR/IND/NYK)"
    assert len(three_teams) <= 28
