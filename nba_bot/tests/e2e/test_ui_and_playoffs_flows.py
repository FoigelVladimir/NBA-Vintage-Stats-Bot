"""E2E flow tests for Sprint 5: Adaptive Monospace Grid, Regular/Playoffs segmentation, and Deep Advanced Profile."""
import pytest
from unittest.mock import AsyncMock

from bot.handlers import player as player_module
from bot.handlers import team as team_module
from bot.keyboards import PlayerNavCallback, TeamNavCallback
from bot.presentation.grid_formatter import MAX_GRID_WIDTH
from tests.conftest import MockStatsProvider, create_mock_callback, create_mock_message


@pytest.fixture(autouse=True)
def setup_mock_stats_providers():
    """Inject mock stats provider for player and team routers during tests."""
    mock_provider = MockStatsProvider()
    player_module.set_stats_provider(mock_provider)
    team_module.set_team_stats_provider(mock_provider)
    yield mock_provider


@pytest.mark.asyncio
async def test_e2e_standings_screen_adaptive_grid_width():
    """E2E Test: Standings table output adheres strictly to <= 30 chars per line (no mobile wrapping)."""
    chat_msg = create_mock_message("placeholder")
    cb_data = TeamNavCallback(action="standings", conference="Western")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await team_module.callback_standings(callback, cb_data)

    chat_msg.edit_text.assert_called_once()
    rendered_text = chat_msg.edit_text.call_args.kwargs["text"]

    # Verify HTML pre block encapsulation
    assert "<pre>" in rendered_text
    assert "</pre>" in rendered_text

    # Extract content inside <pre> tags
    pre_content = rendered_text.split("<pre>")[1].split("</pre>")[0]
    lines = [line for line in pre_content.split("\n") if line.strip()]

    assert len(lines) >= 3  # Header, divider, at least 1 team row
    for i, line in enumerate(lines):
        assert len(line) <= MAX_GRID_WIDTH, (
            f"Line {i} ('{line}') length ({len(line)}) exceeds mobile limit of {MAX_GRID_WIDTH}!"
        )
        assert len(line) == 29, (
            f"Line {i} ('{line}') expected standard width 29, got {len(line)}"
        )

    # Verify column headers
    assert "КОМ" in lines[0]
    assert "W-L" in lines[0]
    assert "WIN%" in lines[0]
    assert "GB" in lines[0]
    assert "STRK" in lines[0]


@pytest.mark.asyncio
async def test_e2e_player_gamelog_regular_season():
    """E2E Test: Clicking Game Log displays regular season matches with '🏀 РЕГ' badges and toggle."""
    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="gamelog", sub_key="regular")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await player_module.handle_player_nav_callback(callback, cb_data)

    chat_msg.edit_text.assert_called_once()
    text = chat_msg.edit_text.call_args.kwargs["text"]
    kb = chat_msg.edit_text.call_args.kwargs["reply_markup"]

    assert "ПОСЛЕДНИЕ МАТЧИ: LeBron James" in text
    assert "🏀 Регулярный чемпионат" in text
    assert "🏀 РЕГ" in text
    assert "PTS" in text
    assert "REB" in text
    assert "AST" in text

    # Verify toggle keyboard contains Regular and Playoffs buttons
    all_btn_texts = [btn.text for row in kb.inline_keyboard for btn in row]
    assert any("Регулярка" in t or "Регулярный" in t for t in all_btn_texts)
    assert any("Плей-офф" in t for t in all_btn_texts)


@pytest.mark.asyncio
async def test_e2e_player_gamelog_playoffs_toggle():
    """E2E Test: Clicking Playoffs toggle renders playoff matches with '🏆 ПО' badges and status."""
    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="gamelog", sub_key="playoffs")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await player_module.handle_player_nav_callback(callback, cb_data)

    chat_msg.edit_text.assert_called_once()
    text = chat_msg.edit_text.call_args.kwargs["text"]

    assert "ПОСЛЕДНИЕ МАТЧИ: LeBron James" in text
    assert "🏆 Матчи Плей-офф" in text
    assert "🏆 ПО" in text
    assert "PTS" in text
    assert "REB" in text


@pytest.mark.asyncio
async def test_e2e_player_deep_advanced_profile_view():
    """E2E Test: Clicking Advanced renders full deep profile with ASCII gauges and shot breakdown."""
    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="advanced")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await player_module.handle_player_nav_callback(callback, cb_data)

    chat_msg.edit_text.assert_called_once()
    text = chat_msg.edit_text.call_args.kwargs["text"]

    # Verify Header
    assert "ПРОДВИНУТЫЙ ПРОФИЛЬ: LeBron James" in text

    # Verify Attack Efficiency & Gauges
    assert "Эффективность атаки:" in text
    assert "True Shooting (TS%):" in text
    assert "Effective FG (eFG%):" in text
    assert "[" in text and "]" in text  # Visual gauge block
    assert "True Usage:" in text
    assert "AST/TOV Ratio:" in text

    # Verify Court Impact
    assert "Влияние на паркете:" in text
    assert "Player Impact (PIE):" in text
    assert "Net Rating:" in text
    assert "On-Court Differential:" in text

    # Verify Shot Distribution
    assert "Карта набора очков:" in text
    assert "Из краски (Paint):" in text
    assert "Средняя дистанция:" in text
    assert "Из-за дуги (3PT):" in text


@pytest.mark.asyncio
async def test_e2e_gamelog_empty_fallback(setup_mock_stats_providers):
    """E2E Test: Empty gamelog results render informative message without errors."""
    mock_provider = setup_mock_stats_providers
    mock_provider.get_game_log = AsyncMock(return_value=[])

    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="gamelog", sub_key="playoffs")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await player_module.handle_player_nav_callback(callback, cb_data)

    chat_msg.edit_text.assert_called_once()
    text = chat_msg.edit_text.call_args.kwargs["text"]
    assert "Матчи не найдены для выбранного типа турнира" in text
