"""Unit tests for Head-to-Head Career Accolades, Season Stub, and Team Rings (Sprint 7.3 Block 3 & 4)."""
import pytest
from unittest.mock import AsyncMock, MagicMock

from bot.analytics.rules.championships_history import TEAM_CHAMPIONSHIPS, get_team_championships
from bot.handlers.compare import handle_compare_mode_choice
from bot.handlers.team import format_team_card_text
from bot.keyboards.compare import CompareNavCallback
from bot.presentation.grid_formatter import (
    MAX_GRID_WIDTH,
    _format_accolade_pair,
    format_comparison_accolades_table,
    format_head_to_head_screen,
)
from bot.schemas.compare import HeadToHeadCompareDTO, PlayerCompareItemDTO
from bot.schemas.ml_features import AIAnalyticsPayloadDTO
from bot.services.official_analytics_service import OfficialAnalyticsService
from tests.conftest import MockStatsProvider


@pytest.fixture
def lebron_and_curry_dto() -> HeadToHeadCompareDTO:
    """Create comparison DTO for LeBron James (2544) vs Stephen Curry (201939)."""
    p1 = PlayerCompareItemDTO(
        player_id=2544,
        player_name="LeBron James",
        team_abbreviation="LAL",
        position="F",
        season="Career",
        pts=27.1,
        reb=7.5,
        ast=7.4,
        usage_pct=31.5,
        plus_minus=7.2,
        on_off_diff=8.5,
    )
    p2 = PlayerCompareItemDTO(
        player_id=201939,
        player_name="Stephen Curry",
        team_abbreviation="GSW",
        position="G",
        season="Career",
        pts=24.8,
        reb=4.7,
        ast=6.4,
        usage_pct=30.1,
        plus_minus=8.4,
        on_off_diff=11.2,
    )
    return HeadToHeadCompareDTO(
        player_1=p1,
        player_2=p2,
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=2544, season="Career", headline="Superstars Battle"),
        compare_mode="career",
    )


def test_h2h_accolades_fourth_block_presence(lebron_and_curry_dto: HeadToHeadCompareDTO):
    """Verify format_head_to_head_screen contains 4th block 'Карьерные достижения' with all 6 categories."""
    rendered = format_head_to_head_screen(lebron_and_curry_dto)

    assert "🏆 <b>Карьерные достижения:</b>" in rendered
    assert "Титулы" in rendered
    assert "MVP лиги" in rendered
    assert "Finals MVP" in rendered
    assert "DPOY" in rendered
    assert "All-NBA" in rendered
    assert "All-Star" in rendered


def test_h2h_accolades_green_indicator_logic():
    """Verify _format_accolade_pair correctly assigns 🟢 to the superior player only."""
    # 4 rings vs 6 rings -> 2nd gets 🟢
    v1, v2 = _format_accolade_pair(4, 6)
    assert v1 == "4"
    assert "6 🟢" in v2

    # 20 All-NBA vs 11 All-NBA -> 1st gets 🟢
    v1, v2 = _format_accolade_pair(20, 11)
    assert "20 🟢" in v1
    assert v2 == "11"

    # 0 DPOY vs 1 DPOY -> 1st is dash, 2nd is 1 🟢
    v1, v2 = _format_accolade_pair(0, 1)
    assert v1 == "0"
    assert "1 🟢" in v2


def test_h2h_accolades_equal_metrics_no_green_indicator():
    """Verify equal accolades or both zeroes produce no green indicator."""
    v1, v2 = _format_accolade_pair(4, 4)
    assert "🟢" not in v1 and "🟢" not in v2
    assert v1 == "4" and v2 == "4"

    v0_1, v0_2 = _format_accolade_pair(0, 0)
    assert v0_1 == "0" and v0_2 == "0"
    unknown1, unknown2 = _format_accolade_pair(None, None)
    assert unknown1 == "—" and unknown2 == "—"
    assert "🟢" not in v0_1 and "🟢" not in v0_2


def test_h2h_accolades_table_strict_30_chars(lebron_and_curry_dto: HeadToHeadCompareDTO):
    """Verify rendered accolades table satisfies Adaptive Monospace Grid width <= 30 characters."""
    accolades_table = format_comparison_accolades_table(lebron_and_curry_dto)
    for line in accolades_table.splitlines():
        if line.strip():
            assert len(line) <= MAX_GRID_WIDTH, f"Line '{line}' exceeds {MAX_GRID_WIDTH} (len={len(line)})"


@pytest.mark.asyncio
async def test_h2h_season_mode_opens_independent_selector(monkeypatch):
    """Changing modes clears the prior FSM and preserves the selected pair."""
    from bot.handlers import compare
    selector = AsyncMock()
    monkeypatch.setattr(compare, 'show_compare_seasons', selector)
    callback = MagicMock()
    callback.answer = AsyncMock()
    state = AsyncMock()
    data = CompareNavCallback(action='season', p1=2544, p2=201939, mode='season')
    await handle_compare_mode_choice(callback, data, state)
    state.clear.assert_awaited_once()
    selector.assert_awaited_once()
    selected = selector.call_args.args[1]
    assert (selected.p1, selected.p2, selected.step) == (2544, 201939, 1)


@pytest.mark.asyncio
async def test_h2h_season_mode_without_message_still_clears_fsm():
    callback = MagicMock(message=None)
    callback.answer = AsyncMock()
    state = AsyncMock()
    data = CompareNavCallback(action='season', p1=2544, p2=201939, mode='season')
    await handle_compare_mode_choice(callback, data, state)
    state.clear.assert_awaited_once()


def test_team_championships_boston_celtics_18():
    """Verify Boston Celtics (1610612738) has 18 titles including 1957, 2008, 2024."""
    rings = get_team_championships(1610612738)
    assert len(rings) == 18
    assert "1957" in rings
    assert "2008" in rings
    assert "2024" in rings


def test_team_championships_la_lakers_17():
    """Verify Los Angeles Lakers (1610612747) has 17 titles including 1949, 2010, 2020."""
    rings = get_team_championships(1610612747)
    assert len(rings) == 17
    assert "1949" in rings
    assert "2010" in rings
    assert "2020" in rings


def test_team_championships_new_york_knicks_3():
    """Verify New York Knicks (1610612752) has 3 confirmed titles: 1970, 1973, 2026."""
    rings = get_team_championships(1610612752)
    assert len(rings) == 3
    assert "2026" in rings
    assert "1970" in rings
    assert "1973" in rings


def test_format_team_card_text_championships_rendering():
    """Verify format_team_card_text correctly renders championship count or dash for zero titles."""
    # Boston Celtics (18 titles)
    bos_card = format_team_card_text(
        team_name="Boston Celtics",
        abbreviation="BOS",
        conference="East",
        division="Atlantic",
        rank=1,
        wins=64,
        losses=18,
        streak="W3",
        l10="8-2",
        team_id=1610612738,
    )
    assert "🏆 Чемпион NBA · подтверждено в архиве (18):" in bos_card
    assert "2024" in bos_card

    # Team with 0 titles (e.g. Phoenix Suns 1610612756)
    phx_card = format_team_card_text(
        team_name="Phoenix Suns",
        abbreviation="PHX",
        conference="West",
        division="Pacific",
        rank=6,
        wins=49,
        losses=33,
        streak="L1",
        l10="5-5",
        team_id=1610612756,
    )
    assert "🏆 Чемпион NBA: —" in phx_card
