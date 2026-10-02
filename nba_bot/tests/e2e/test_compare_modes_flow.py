"""E2E flow tests for Sprint 6.6 Head-to-Head 2.0 (Career vs Season, USG%, +/-, On/Off)."""
import pytest
from unittest.mock import AsyncMock

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from bot.handlers import compare as compare_module
from bot.handlers import player as player_module
from bot.keyboards import (
    CompareNavCallback,
    PlayerNavCallback,
    get_compare_cancel_kb,
    get_compare_mode_kb,
    get_compare_screen_kb,
)
from bot.presentation.grid_formatter import MAX_GRID_WIDTH
from bot.services.official_analytics_service import OfficialAnalyticsService
from bot.services.player_search import PlayerSearchService
from tests.conftest import MockStatsProvider, create_mock_callback, create_mock_message


@pytest.fixture(autouse=True)
def setup_compare_test_env():
    """Setup mocked stats provider, analytics service, and player search."""
    mock_stats = MockStatsProvider()
    analytics_svc = OfficialAnalyticsService(stats_provider=mock_stats)
    compare_module.set_stats_provider(mock_stats)
    compare_module.set_analytics_service(analytics_svc)
    player_module.set_stats_provider(mock_stats)

    search_svc = PlayerSearchService()
    search_svc.set_players([
        {"id": 2544, "full_name": "LeBron James", "is_active": True},
        {"id": 201939, "full_name": "Stephen Curry", "is_active": True},
        {"id": 1629029, "full_name": "Luka Doncic", "is_active": True},
    ])
    compare_module.set_player_search_service(search_svc)
    yield


@pytest.fixture
def fsm_context() -> FSMContext:
    """Create in-memory FSMContext."""
    storage = MemoryStorage()
    key = StorageKey(bot_id=101, chat_id=999, user_id=999)
    return FSMContext(storage=storage, key=key)


@pytest.mark.asyncio
async def test_e2e_start_compare_triggers_fsm(fsm_context: FSMContext):
    """Test 1: Starting comparison from player card sets FSM state and displays prompt."""
    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=201939, action="compare")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await compare_module.handle_start_compare(callback, fsm_context)

    current_state = await fsm_context.get_state()
    assert current_state == compare_module.ComparisonState.waiting_for_second_player.state

    state_data = await fsm_context.get_data()
    assert state_data.get("player1_id") == 201939

    chat_msg.edit_text.assert_called_once()
    prompt_text = chat_msg.edit_text.call_args.kwargs["text"]
    kb = chat_msg.edit_text.call_args.kwargs["reply_markup"]

    assert "Сравнение игроков" in prompt_text
    all_btn_texts = [btn.text for row in kb.inline_keyboard for btn in row]
    assert any("Отмена" in t for t in all_btn_texts)


@pytest.mark.asyncio
async def test_e2e_prompt_compare_mode_keyboard():
    """Test 2: prompt_compare_mode displays mode selection buttons for Career and Season."""
    chat_msg = create_mock_message("placeholder")
    await compare_module.prompt_compare_mode(chat_msg, p1_id=201939, p2_id=2544, is_edit=True)

    chat_msg.edit_text.assert_called_once()
    text = chat_msg.edit_text.call_args.kwargs["text"]
    kb = chat_msg.edit_text.call_args.kwargs["reply_markup"]

    assert "Сравнение игроков" in text
    assert "Stephen Curry" in text
    assert "LeBron James" in text
    assert "За всю карьеру" in text
    assert "По сезонам" in text

    all_btn_texts = [btn.text for row in kb.inline_keyboard for btn in row]
    assert any("За всю карьеру" in t for t in all_btn_texts)
    assert any("По сезонам" in t for t in all_btn_texts)
    assert any("Отмена" in t for t in all_btn_texts)


@pytest.mark.asyncio
async def test_e2e_select_career_mode_renders_table_with_impact_metrics(fsm_context: FSMContext):
    """Test 3: Selecting 'За всю карьеру' renders career stats with impact metrics table."""
    chat_msg = create_mock_message("placeholder")
    cb_data = CompareNavCallback(action="career", p1=201939, p2=2544, mode="career")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await compare_module.handle_compare_mode_choice(callback, cb_data, fsm_context)

    # State should be cleared
    assert await fsm_context.get_state() is None

    chat_msg.edit_text.assert_called_once()
    rendered_text = chat_msg.edit_text.call_args.kwargs["text"]
    kb = chat_msg.edit_text.call_args.kwargs["reply_markup"]

    # Verify header and players
    assert "Stephen Curry" in rendered_text
    assert "LeBron James" in rendered_text
    assert "КАРЬЕРА" in rendered_text or "За всю карьеру" in rendered_text

    # Verify Block 3 (Impact & Usage)
    assert "📊 <b>Влияние и задействование:</b>" in rendered_text
    assert "USG%" in rendered_text
    assert "+/-" in rendered_text
    assert "On/Off" in rendered_text

    # Verify line widths <= 30 chars
    for pre_block in rendered_text.split("<pre>")[1:]:
        block_text = pre_block.split("</pre>")[0]
        for line in block_text.split("\n"):
            if line.strip():
                assert len(line) <= MAX_GRID_WIDTH, f"Line '{line}' exceeds max width {MAX_GRID_WIDTH}"

    # Verify keyboard has switch to seasons button
    all_btn_texts = [btn.text for row in kb.inline_keyboard for btn in row]
    assert any("Сравнить по сезонам" in t for t in all_btn_texts)


@pytest.mark.asyncio
async def test_e2e_switch_to_season_mode_renders_season_table(fsm_context: FSMContext):
    """Test 4: Switching to season mode renders specific season stats with green indicators."""
    chat_msg = create_mock_message("placeholder")
    cb_data = CompareNavCallback(action="season", p1=201939, p2=2544, mode="season")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await compare_module.handle_compare_mode_choice(callback, cb_data, fsm_context)

    chat_msg.edit_text.assert_called_once()
    rendered_text = chat_msg.edit_text.call_args.kwargs["text"]
    kb = chat_msg.edit_text.call_args.kwargs["reply_markup"]

    # Verify seasons shown
    assert "2024-25" in rendered_text
    assert "📊 <b>Влияние и задействование:</b>" in rendered_text
    assert "🟢" in rendered_text

    # Verify line widths <= 30 chars
    for pre_block in rendered_text.split("<pre>")[1:]:
        block_text = pre_block.split("</pre>")[0]
        for line in block_text.split("\n"):
            if line.strip():
                assert len(line) <= MAX_GRID_WIDTH

    # Verify keyboard has switch to career button
    all_btn_texts = [btn.text for row in kb.inline_keyboard for btn in row]
    assert any("Сравнить за всю карьеру" in t for t in all_btn_texts)


@pytest.mark.asyncio
async def test_e2e_switch_back_to_career_mode(fsm_context: FSMContext):
    """Test 5: Switching back from season mode to career mode updates seamlessly."""
    chat_msg = create_mock_message("placeholder")
    # First in season mode
    cb_season = CompareNavCallback(action="season", p1=201939, p2=2544, mode="season")
    callback_season = create_mock_callback(cb_season.pack(), message=chat_msg)
    await compare_module.handle_compare_mode_choice(callback_season, cb_season, fsm_context)

    # Then switch back to career
    cb_career = CompareNavCallback(action="career", p1=201939, p2=2544, mode="career")
    callback_career = create_mock_callback(cb_career.pack(), message=chat_msg)
    await compare_module.handle_compare_mode_choice(callback_career, cb_career, fsm_context)

    rendered_text = chat_msg.edit_text.call_args.kwargs["text"]
    kb = chat_msg.edit_text.call_args.kwargs["reply_markup"]

    assert "КАРЬЕРА" in rendered_text or "За всю карьеру" in rendered_text
    all_btn_texts = [btn.text for row in kb.inline_keyboard for btn in row]
    assert any("Сравнить по сезонам" in t for t in all_btn_texts)


@pytest.mark.asyncio
async def test_e2e_compare_mode_cancel_restores_card(fsm_context: FSMContext):
    """Test 6: Cancelling comparison clears FSM and restores primary player's card."""
    await fsm_context.set_state(compare_module.ComparisonState.waiting_for_second_player)
    await fsm_context.update_data(player1_id=201939)

    chat_msg = create_mock_message("placeholder")
    cb_data = CompareNavCallback(action="cancel", p1=201939)
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await compare_module.handle_cancel_compare(callback, cb_data, fsm_context)

    assert await fsm_context.get_state() is None
    assert chat_msg.edit_caption.called or chat_msg.edit_text.called
    caption = (
        chat_msg.edit_caption.call_args.kwargs.get("caption")
        if chat_msg.edit_caption.called
        else chat_msg.edit_text.call_args.kwargs.get("text")
    )
    assert "Stephen Curry" in caption
