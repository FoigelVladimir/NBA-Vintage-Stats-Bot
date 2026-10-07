"""Unit tests for Sprint 8.15: Elimination of synthetic H2H impact metrics, career totals comparison, and weight format purity."""
import pytest

from bot.presentation.grid_formatter import (
    MAX_GRID_WIDTH,
    format_comparison_impact_table,
    format_comparison_table,
    format_comparison_totals_table,
    format_head_to_head_screen,
    format_weight,
)
from bot.schemas.compare import HeadToHeadCompareDTO, PlayerCompareItemDTO
from bot.schemas.ml_features import AIAnalyticsPayloadDTO, OfficialMetricsDTO
from bot.services.nba_api_adapter import NBAApiAdapter
from bot.services.official_analytics_service import OfficialAnalyticsService
from tests.conftest import MockStatsProvider


@pytest.mark.asyncio
async def test_jokic_and_doncic_not_synthetic_hardcoded_metrics():
    """Test 1: Verify Jokic and Doncic do NOT have identical synthetic metrics (28.5%, 5.4, 11.2)."""
    from bot.schemas.stats import PlayerAdvancedStatsDTO
    class DistinctStats(MockStatsProvider):
        async def get_advanced_stats(self, player_id):
            return PlayerAdvancedStatsDTO(season="Career", usg_pct=30.1 if player_id == 203999 else 35.2)
    adapter = DistinctStats()
    analytics = OfficialAnalyticsService(stats_provider=adapter)

    # Jokic (203999) vs Doncic (1629029)
    dto = await analytics.build_compare_payload(
        player1_id=203999,
        player2_id=1629029,
        compare_mode="career",
    )

    # 1. Neither player should have the synthetic 28.5% USG%
    assert dto.player_1.usage_pct != 28.5, "Jokic should not have synthetic 28.5% usage!"
    assert dto.player_2.usage_pct != 28.5, "Doncic should not have synthetic 28.5% usage!"

    assert dto.player_1.usage_pct == 30.1
    assert dto.player_2.usage_pct == 35.2

    # 2. Both players should have real, distinct usage calculations
    if dto.player_1.usage_pct is not None and dto.player_2.usage_pct is not None:
        assert dto.player_1.usage_pct != dto.player_2.usage_pct, "Jokic and Doncic should have distinct usage percentages!"

    # 3. Formatted impact table should not have hardcoded synthetic numbers
    impact_tbl = format_comparison_impact_table(dto)
    assert "28.5%" not in impact_tbl, "Impact table must not display synthetic 28.5%!"


@pytest.mark.asyncio
async def test_career_totals_block_structure_and_indicators():
    """Test 2: Verify career totals block contains Games, Points, Rebounds, Assists with 🟢 and <= 30 chars."""
    p1 = PlayerCompareItemDTO(
        player_id=2544,
        player_name="LeBron James",
        season="Career",
        pts=27.1,
        reb=7.5,
        ast=7.4,
        career_gp=1492,
        career_pts=40474,
        career_reb=11185,
        career_ast=11009,
    )
    p2 = PlayerCompareItemDTO(
        player_id=201939,
        player_name="Stephen Curry",
        season="Career",
        pts=24.8,
        reb=4.7,
        ast=6.4,
        career_gp=956,
        career_pts=23668,
        career_reb=4509,
        career_ast=6119,
    )
    dto = HeadToHeadCompareDTO(
        player_1=p1,
        player_2=p2,
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=2544, season="Career"),
        compare_mode="career",
    )

    totals_table = format_comparison_totals_table(dto)
    lines = totals_table.split("\n")
    assert len(lines) == 4, f"Expected 4 metric rows, got {len(lines)}"

    # Check metric names and thousand separators
    assert any("Матчи" in line and "1,492 🟢" in line and "956" in line for line in lines)
    assert any("Очки" in line and "40,474 🟢" in line and "23,668" in line for line in lines)
    assert any("Подборы" in line and "11,185 🟢" in line and "4,509" in line for line in lines)
    assert any("Передачи" in line and "11,009 🟢" in line and "6,119" in line for line in lines)

    # Check strict mobile Telegram width <= 30
    for line in lines:
        assert len(line) <= MAX_GRID_WIDTH, f"Line '{line}' exceeds {MAX_GRID_WIDTH} chars (len={len(line)})"

    # Check full screen format
    screen = format_comparison_table(dto)
    assert "📦 <b>Тоталы за карьеру:</b>" in screen
    assert "Матчи" in screen
    assert "Очки" in screen
    assert "Подборы" in screen
    assert "Передачи" in screen

    # Check all monospace pre blocks in screen <= 30
    for block in screen.split("<pre>")[1:]:
        content = block.split("</pre>")[0]
        for line in content.split("\n"):
            if line.strip():
                assert len(line) <= MAX_GRID_WIDTH, f"Line '{line}' exceeds {MAX_GRID_WIDTH} (len={len(line)})"


@pytest.mark.asyncio
async def test_career_totals_dto_assembly_from_provider():
    """Test 3: Verify build_compare_payload fills career totals from career stats in career mode."""
    provider = MockStatsProvider()
    analytics = OfficialAnalyticsService(stats_provider=provider)

    # Curry (201939) vs Doncic (1629029)
    dto = await analytics.build_compare_payload(
        player1_id=201939,
        player2_id=1629029,
        compare_mode="career",
    )

    assert dto.player_1.career_gp == 950
    assert dto.player_1.career_pts == 23500
    assert dto.player_1.career_reb == 4500
    assert dto.player_1.career_ast == 6000

    assert dto.player_2.career_gp == 400
    assert dto.player_2.career_pts == 11500
    assert dto.player_2.career_reb == 3400
    assert dto.player_2.career_ast == 3300

    totals_tbl = format_comparison_totals_table(dto)
    for line in totals_tbl.split("\n"):
        assert len(line) <= MAX_GRID_WIDTH


def test_format_weight_deduplication_and_roster_formatting():
    """Test 4: Verify format_weight prevents duplicate 'lbs' and cleans dirty strings."""
    # Direct conversions
    assert format_weight(216) == "98 кг (216 lbs)"
    assert format_weight("216") == "98 кг (216 lbs)"
    assert format_weight("216 lbs") == "98 кг (216 lbs)"

    # Clean valid already formatted
    assert format_weight("98 кг (216 lbs)") == "98 кг (216 lbs)"

    # Eliminate duplicate lbs bug: "98 кг (216 lbs) lbs" -> "98 кг (216 lbs)"
    assert format_weight("98 кг (216 lbs) lbs") == "98 кг (216 lbs)"
    assert format_weight("98 кг (216 lbs)   lbs") == "98 кг (216 lbs)"

    # Edge cases
    assert format_weight(None) == "N/A"
    assert format_weight("") == "N/A"
    assert format_weight("N/A") == "N/A"

    # Roster line assembly test: strictly ends with (216 lbs) without duplicate lbs
    height = "1.98 м (6'6\")"
    weight_raw = "98 кг (216 lbs) lbs"
    clean_w = format_weight(weight_raw)
    line = f"• #23 <b>Michael Jordan</b> (SG) │ {height} │ {clean_w}"

    assert clean_w == "98 кг (216 lbs)"
    assert line.endswith("98 кг (216 lbs)")
    assert "lbs lbs" not in line
    assert "(216 lbs) lbs" not in line
