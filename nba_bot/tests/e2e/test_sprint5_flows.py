"""E2E flow tests for Sub-Sprint 5.2: Head-to-Head Comparison, FSM, and AI Lab stub."""
import pytest
from unittest.mock import AsyncMock, MagicMock

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.storage.base import StorageKey

from bot.handlers import compare as compare_module
from bot.handlers import player as player_module
from bot.keyboards import (
    CompareNavCallback,
    PlayerNavCallback,
    get_compare_cancel_kb,
)
from bot.presentation.grid_formatter import MAX_GRID_WIDTH
from bot.schemas.player import PlayerSearchResult
from bot.services.official_analytics_service import OfficialAnalyticsService
from bot.services.player_search import PlayerSearchService
from tests.conftest import MockStatsProvider, create_mock_callback, create_mock_message


@pytest.fixture(autouse=True)
def setup_compare_test_env():
    """Setup mocked services and repositories for compare router."""
    mock_stats = MockStatsProvider()
    analytics_svc = OfficialAnalyticsService(stats_provider=mock_stats)
    compare_module.set_stats_provider(mock_stats)
    compare_module.set_analytics_service(analytics_svc)
    player_module.set_stats_provider(mock_stats)

    # Setup mocked search service with predictable test dataset
    search_svc = PlayerSearchService()
    search_svc.set_players([
        {"id": 2544, "full_name": "LeBron James", "is_active": True},
        {"id": 201939, "full_name": "Stephen Curry", "is_active": True},
        {"id": 1629029, "full_name": "Luka Doncic", "is_active": True},
        {"id": 209, "full_name": "Dell Curry", "is_active": False},
        {"id": 203552, "full_name": "Seth Curry", "is_active": False},
    ])
    compare_module.set_player_search_service(search_svc)
    yield


@pytest.fixture
def fsm_context() -> FSMContext:
    """Create in-memory FSMContext for testing state transitions."""
    storage = MemoryStorage()
    key = StorageKey(bot_id=123, chat_id=123456, user_id=123456)
    return FSMContext(storage=storage, key=key)


@pytest.mark.asyncio
async def test_e2e_compare_button_starts_fsm(fsm_context):
    """E2E Test: Clicking '⚖️ Сравнить' in player card sets ComparisonState and displays prompt with cancel."""
    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="compare")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await compare_module.handle_start_compare(callback, fsm_context)

    # Verify FSM state is set
    current_state = await fsm_context.get_state()
    assert current_state == compare_module.ComparisonState.waiting_for_second_player.state

    # Verify stored state data
    state_data = await fsm_context.get_data()
    assert state_data.get("player1_id") == 2544

    # Verify prompt message and cancel button
    chat_msg.edit_text.assert_called_once()
    prompt_text = chat_msg.edit_text.call_args.kwargs["text"]
    kb = chat_msg.edit_text.call_args.kwargs["reply_markup"]

    assert "Сравнение игроков" in prompt_text
    assert "Введите имя или фамилию второго игрока" in prompt_text
    all_btn_texts = [btn.text for row in kb.inline_keyboard for btn in row]
    assert any("Отмена" in t for t in all_btn_texts)


@pytest.mark.asyncio
async def test_e2e_compare_fsm_cancel_returns_to_card(fsm_context):
    """E2E Test: Clicking '❌ Отмена' clears FSM state and restores primary player's card."""
    await fsm_context.set_state(compare_module.ComparisonState.waiting_for_second_player)
    await fsm_context.update_data(player1_id=2544)

    chat_msg = create_mock_message("placeholder")
    cb_data = CompareNavCallback(action="cancel", p1=2544)
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await compare_module.handle_cancel_compare(callback, cb_data, fsm_context)

    # Verify FSM state cleared
    assert await fsm_context.get_state() is None

    # Verify player card is re-sent/edited
    assert chat_msg.edit_caption.called or chat_msg.edit_text.called
    caption = (
        chat_msg.edit_caption.call_args.kwargs.get("caption")
        if chat_msg.edit_caption.called
        else chat_msg.edit_text.call_args.kwargs.get("text")
    )
    assert "LeBron James" in caption


@pytest.mark.asyncio
async def test_e2e_compare_single_candidate_match(fsm_context):
    """E2E Test: Entering unique second player name immediately renders monospace comparison screen."""
    await fsm_context.set_state(compare_module.ComparisonState.waiting_for_second_player)
    await fsm_context.update_data(player1_id=2544)

    user_msg = create_mock_message("Doncic")
    await compare_module.handle_second_player_input(user_msg, fsm_context)

    # Verify state cleared upon successful selection
    assert await fsm_context.get_state() is None

    # Verify comparison message sent
    user_msg.answer.assert_called_once()
    rendered_text = user_msg.answer.call_args.kwargs["text"]
    kb = user_msg.answer.call_args.kwargs["reply_markup"]

    # Verify header and players
    assert "СРАВНЕНИЕ ИГРОКОВ" in rendered_text
    assert "LeBron James" in rendered_text
    assert "Luka Doncic" in rendered_text

    # Verify monospace blocks <= 30 chars
    assert "<pre>" in rendered_text
    assert "</pre>" in rendered_text
    for pre_block in rendered_text.split("<pre>")[1:]:
        content = pre_block.split("</pre>")[0]
        for line in content.split("\n"):
            if line.strip():
                assert len(line) <= MAX_GRID_WIDTH, f"Line '{line}' exceeds {MAX_GRID_WIDTH}"

    # Verify AI Lab banner
    assert "НЕЙРОСЕТЕВОЙ АНАЛИЗ (AI LAB)" not in rendered_text
    assert "Спринт 6" not in rendered_text

    # Verify action buttons under comparison screen
    all_btn_texts = [btn.text for row in kb.inline_keyboard for btn in row]
    assert any("Сменить второго игрока" in t for t in all_btn_texts)
    assert any("Назад в карточку" in t for t in all_btn_texts)
    assert any("Главное меню" in t for t in all_btn_texts)


@pytest.mark.asyncio
async def test_e2e_compare_multiple_candidates_picker(fsm_context):
    """E2E Test: Query matching multiple players displays candidate picker buttons."""
    await fsm_context.set_state(compare_module.ComparisonState.waiting_for_second_player)
    await fsm_context.update_data(player1_id=2544)

    user_msg = create_mock_message("Curry")
    await compare_module.handle_second_player_input(user_msg, fsm_context)

    user_msg.answer.assert_called_once()
    text = user_msg.answer.call_args.kwargs["text"]
    kb = user_msg.answer.call_args.kwargs["reply_markup"]

    assert "Найдено несколько кандидатов" in text
    all_btn_texts = [btn.text for row in kb.inline_keyboard for btn in row]
    assert any("Stephen Curry" in t for t in all_btn_texts)
    assert any("Seth Curry" in t for t in all_btn_texts)
    assert any("Dell Curry" in t for t in all_btn_texts)
    assert any("Отмена" in t for t in all_btn_texts)


@pytest.mark.asyncio
async def test_e2e_compare_candidate_picked_renders_screen(fsm_context):
    """E2E Test: Picking a candidate from inline list renders comparison screen."""
    chat_msg = create_mock_message("placeholder")
    cb_data = CompareNavCallback(action="pick", p1=2544, p2=201939)
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await compare_module.handle_candidate_pick(callback, cb_data, fsm_context)

    chat_msg.edit_text.assert_called_once()
    rendered_text = chat_msg.edit_text.call_args.kwargs["text"]

    assert "СРАВНЕНИЕ ИГРОКОВ" in rendered_text
    assert "LeBron James" in rendered_text
    assert "Stephen Curry" in rendered_text
    assert "🟢" in rendered_text
    assert "AI LAB" not in rendered_text


@pytest.mark.asyncio
async def test_e2e_compare_same_player_rejected(fsm_context):
    """E2E Test: Attempting to compare a player with themselves is prevented with a warning."""
    await fsm_context.set_state(compare_module.ComparisonState.waiting_for_second_player)
    await fsm_context.update_data(player1_id=2544)

    user_msg = create_mock_message("LeBron")
    await compare_module.handle_second_player_input(user_msg, fsm_context)

    user_msg.answer.assert_called_once()
    text = user_msg.answer.call_args.kwargs["text"]
    assert "Нельзя сравнивать игрока с самим собой" in text
