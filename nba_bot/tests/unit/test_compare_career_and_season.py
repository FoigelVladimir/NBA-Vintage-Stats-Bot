"""Unit tests for Sprint 6.6 Head-to-Head 2.0 (Career vs Season, USG%, +/-, On/Off)."""
import pytest
from pydantic import ValidationError

from bot.analytics.feature_extractor import FeatureExtractor
from bot.presentation.grid_formatter import (
    MAX_GRID_WIDTH,
    format_comparison_impact_table,
    format_comparison_table,
    format_head_to_head_screen,
)
from bot.schemas.compare import HeadToHeadCompareDTO, PlayerCompareItemDTO
from bot.schemas.ml_features import AIAnalyticsPayloadDTO, OfficialMetricsDTO
from bot.services.official_analytics_service import OfficialAnalyticsService
from tests.conftest import MockStatsProvider


@pytest.fixture
def mock_analytics_service() -> OfficialAnalyticsService:
    provider = MockStatsProvider()
    return OfficialAnalyticsService(stats_provider=provider)


@pytest.mark.asyncio
async def test_build_compare_dto_career_mode(mock_analytics_service: OfficialAnalyticsService):
    """Test 1: Verify assembly of HeadToHeadCompareDTO for career mode."""
    # Curry (201939) vs LeBron (2544) in career mode
    dto = await mock_analytics_service.build_compare_payload(
        player1_id=201939,
        player2_id=2544,
        compare_mode="career",
    )

    assert dto.compare_mode == "career"
    assert dto.player_1.player_name == "Stephen Curry"
    assert dto.player_1.season == "Career"
    assert dto.player_1.pts == 24.8
    assert dto.player_1.reb == 4.7
    assert dto.player_1.ast == 6.4

    assert dto.player_2.player_name == "LeBron James"
    assert dto.player_2.season == "Career"
    assert dto.player_2.pts == 27.1
    assert dto.player_2.reb == 7.5
    assert dto.player_2.ast == 7.4


@pytest.mark.asyncio
async def test_build_compare_dto_season_mode(mock_analytics_service: OfficialAnalyticsService):
    """Test 2: Verify assembly of HeadToHeadCompareDTO for season mode with distinct seasons."""
    dto = await mock_analytics_service.build_compare_payload(
        player1_id=201939,
        player2_id=2544,
        compare_mode="season",
        season1="2024-25",
        season2="2023-24",
    )

    assert dto.compare_mode == "season"
    assert dto.player_1.season == "2024-25"
    assert dto.player_2.season == "2023-24"
    assert dto.player_1.pts == 26.4
    assert dto.player_2.pts == 26.0  # From mock season detail
    assert dto.player_1.usage_pct is not None


def test_impact_metrics_usg_green_indicator():
    """Test 3: Verify green indicator 🟢 assignment for higher USG%."""
    metrics = OfficialMetricsDTO()
    p1 = PlayerCompareItemDTO(
        player_id=1,
        player_name="Luka Doncic",
        season="2024-25",
        usage_pct=34.5,
        plus_minus=4.5,
        on_off_diff=6.0,
        official_metrics=metrics,
    )
    p2 = PlayerCompareItemDTO(
        player_id=2,
        player_name="Stephen Curry",
        season="2024-25",
        usage_pct=29.2,
        plus_minus=4.5,
        on_off_diff=6.0,
        official_metrics=metrics,
    )
    dto = HeadToHeadCompareDTO(
        player_1=p1,
        player_2=p2,
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=1, season="2024-25"),
        compare_mode="season",
    )

    impact_tbl = format_comparison_impact_table(dto)
    lines = [line for line in impact_tbl.split("\n") if "USG%" in line]
    assert len(lines) == 1
    usg_line = lines[0]
    # Luka has higher USG%, so Luka (first col) must have 🟢
    assert "🟢" in usg_line
    parts = usg_line.split()
    assert "34.5%" in usg_line
    assert "29.2%" in usg_line


def test_impact_metrics_plus_minus_green_indicator():
    """Test 4: Verify green indicator 🟢 assignment for higher +/-."""
    metrics = OfficialMetricsDTO()
    p1 = PlayerCompareItemDTO(
        player_id=1,
        player_name="Player A",
        season="2024-25",
        usage_pct=25.0,
        plus_minus=3.2,
        on_off_diff=4.0,
        official_metrics=metrics,
    )
    p2 = PlayerCompareItemDTO(
        player_id=2,
        player_name="Player B",
        season="2024-25",
        usage_pct=25.0,
        plus_minus=7.8,
        on_off_diff=4.0,
        official_metrics=metrics,
    )
    dto = HeadToHeadCompareDTO(
        player_1=p1,
        player_2=p2,
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=1, season="2024-25"),
        compare_mode="season",
    )

    impact_tbl = format_comparison_impact_table(dto)
    pm_lines = [line for line in impact_tbl.split("\n") if "+/-" in line]
    assert len(pm_lines) == 1
    pm_line = pm_lines[0]
    assert "+7.8" in pm_line
    assert "🟢" in pm_line


def test_impact_metrics_on_off_diff_green_indicator():
    """Test 5: Verify green indicator 🟢 assignment for higher On/Off Net Rating differential."""
    metrics = OfficialMetricsDTO()
    p1 = PlayerCompareItemDTO(
        player_id=1,
        player_name="Nikola Jokic",
        season="2024-25",
        usage_pct=28.0,
        plus_minus=8.0,
        on_off_diff=14.2,
        official_metrics=metrics,
    )
    p2 = PlayerCompareItemDTO(
        player_id=2,
        player_name="Joel Embiid",
        season="2024-25",
        usage_pct=33.0,
        plus_minus=7.0,
        on_off_diff=8.5,
        official_metrics=metrics,
    )
    dto = HeadToHeadCompareDTO(
        player_1=p1,
        player_2=p2,
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=1, season="2024-25"),
        compare_mode="season",
    )

    impact_tbl = format_comparison_impact_table(dto)
    on_off_lines = [line for line in impact_tbl.split("\n") if "On/Off" in line]
    assert len(on_off_lines) == 1
    on_off_line = on_off_lines[0]
    assert "+14.2" in on_off_line
    assert "🟢" in on_off_line


def test_monospace_grid_strictly_under_or_equal_30_chars():
    """Test 6: Verify all rendered monospace lines adhere strictly to MAX_GRID_WIDTH <= 30."""
    metrics = OfficialMetricsDTO()
    p1 = PlayerCompareItemDTO(
        player_id=1,
        player_name="Stephen Curry",
        season="2015-16",
        usage_pct=32.6,
        plus_minus=12.5,
        on_off_diff=18.4,
        official_metrics=metrics,
    )
    p2 = PlayerCompareItemDTO(
        player_id=2,
        player_name="James Harden",
        season="2018-19",
        usage_pct=40.5,
        plus_minus=6.3,
        on_off_diff=7.2,
        official_metrics=metrics,
    )
    dto = HeadToHeadCompareDTO(
        player_1=p1,
        player_2=p2,
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=1, season="2015-16"),
        compare_mode="season",
    )

    impact_table = format_comparison_impact_table(dto)
    for line in impact_table.split("\n"):
        assert len(line) <= MAX_GRID_WIDTH, f"Line '{line}' exceeds max width {MAX_GRID_WIDTH} (len={len(line)})"

    screen = format_comparison_table(dto)
    assert "📊 <b>Влияние и задействование:</b>" in screen
    for block in screen.split("<pre>")[1:]:
        content = block.split("</pre>")[0]
        for line in content.split("\n"):
            if line.strip():
                assert len(line) <= MAX_GRID_WIDTH, f"Monospace line '{line}' exceeds {MAX_GRID_WIDTH}"


@pytest.mark.asyncio
async def test_historical_era_guard_pre_1996_outputs_dash(mock_analytics_service: OfficialAnalyticsService):
    """Test 7: Verify historical players/seasons (<1996) safely display ' — ' without crashing."""
    # Compare 1995-96 season detail
    dto = await mock_analytics_service.build_compare_payload(
        player1_id=255,  # Grant Hill (1995-96)
        player2_id=2544,
        compare_mode="season",
        season1="1995-96",
        season2="1995-96",
    )

    # 1995-96 had no play-by-play +/- or on/off tracking
    assert dto.player_1.plus_minus is None
    assert dto.player_1.on_off_diff is None

    impact_tbl = format_comparison_impact_table(dto)
    for line in impact_tbl.split("\n"):
        assert len(line) <= MAX_GRID_WIDTH
        if "+/-" in line or "On/Off" in line:
            assert "—" in line


def test_compare_dto_frozen_immutability():
    """Test 8: Verify HeadToHeadCompareDTO and PlayerCompareItemDTO immutability."""
    metrics = OfficialMetricsDTO()
    p1 = PlayerCompareItemDTO(
        player_id=1,
        player_name="Curry",
        season="Career",
        usage_pct=31.2,
        plus_minus=5.0,
        on_off_diff=8.0,
        official_metrics=metrics,
    )
    p2 = PlayerCompareItemDTO(
        player_id=2,
        player_name="Harden",
        season="Career",
        usage_pct=35.0,
        plus_minus=4.0,
        on_off_diff=6.0,
        official_metrics=metrics,
    )
    dto = HeadToHeadCompareDTO(
        player_1=p1,
        player_2=p2,
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=1, season="Career"),
        compare_mode="career",
    )

    with pytest.raises(ValidationError):
        p1.usage_pct = 33.0  # type: ignore

    with pytest.raises(ValidationError):
        dto.compare_mode = "season"  # type: ignore
