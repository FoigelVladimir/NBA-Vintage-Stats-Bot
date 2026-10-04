"""End-to-End (E2E) test for the Player Rating OVR flow and navigation stack preservation."""
import pytest
from aiogram.types import InlineKeyboardMarkup

from bot.handlers import player as player_module
from bot.keyboards import PlayerNavCallback
from tests.conftest import (
    MockStatsProvider,
    create_mock_callback,
    create_mock_message,
)


@pytest.fixture(autouse=True)
def inject_mock_stats_provider():
    """Inject predictable MockStatsProvider into player handler for E2E tests."""
    original_provider = player_module.stats_provider
    mock_prov = MockStatsProvider()
    player_module.stats_provider = mock_prov
    yield mock_prov
    player_module.stats_provider = original_provider


@pytest.mark.asyncio
async def test_e2e_player_rating_flow_and_navigation():
    """E2E Test: Player card has no separate OVR button -> click '🧠 AI Аналитика' -> AI Lab screen -> click '⬅️ В карточку игрока'."""
    # 1. Primary card rendering with back_to context
    msg = create_mock_message("placeholder")
    await player_module.send_player_card(msg, player_id=2544, is_edit=False, back_to="search")

    msg.answer.assert_called_once()
    initial_kb: InlineKeyboardMarkup = msg.answer.call_args.kwargs["reply_markup"]

    # Verify [ ⭐ Рейтинг OVR ] button is ABSENT
    rating_btn = None
    ai_btn = None
    for row in initial_kb.inline_keyboard:
        for btn in row:
            if "Рейтинг OVR" in btn.text:
                rating_btn = btn
            elif "AI Аналитика" in btn.text:
                ai_btn = btn

    assert rating_btn is None, "Button [ ⭐ Рейтинг OVR ] must NOT be present on player card keyboard"
    assert ai_btn is not None, "Button [ 🧠 AI Аналитика ] must be present on player card keyboard"

    ai_cb = PlayerNavCallback.unpack(ai_btn.callback_data)
    assert ai_cb.action == "ai_insight"
    assert ai_cb.player_id == 2544
    assert ai_cb.back_to == "search"

    # 2. Click [ 🧠 AI Аналитика ]
    chat_msg = create_mock_message("placeholder")
    callback = create_mock_callback(ai_btn.callback_data, message=chat_msg)
    await player_module.handle_player_nav_callback(callback, ai_cb)

    chat_msg.edit_text.assert_called_once()
    rating_text = chat_msg.edit_text.call_args.kwargs["text"]
    rating_kb: InlineKeyboardMarkup = chat_msg.edit_text.call_args.kwargs["reply_markup"]

    # Verify AI Lab header, monospace <pre> block, and core metrics
    assert "AI LAB: АНАЛИТИЧЕСКИЙ ПРОФИЛЬ" in rating_text
    assert "<pre>" in rating_text and "</pre>" in rating_text
    assert "⭐ OVR:" in rating_text
    assert "SCO " in rating_text
    assert "PLM " in rating_text
    assert "DEF " in rating_text
    assert "REB " in rating_text
    assert "IMP " in rating_text
    assert "AI Scouting Report:" in rating_text

    # Verify no textual plus/minus blocks
    assert "плюсы" not in rating_text.lower()
    assert "минусы" not in rating_text.lower()

    # 3. Find and click [ ⬅️ В карточку игрока ]
    back_to_card_btn = None
    home_btn = None
    for row in rating_kb.inline_keyboard:
        for btn in row:
            if "В карточку игрока" in btn.text:
                back_to_card_btn = btn
            elif "Главное меню" in btn.text:
                home_btn = btn

    assert back_to_card_btn is not None, "Button [ ⬅️ В карточку игрока ] must be present"
    assert home_btn is not None, "Button [ 🏠 Главное меню ] must be present"

    back_cb = PlayerNavCallback.unpack(back_to_card_btn.callback_data)
    assert back_cb.action == "card"
    assert back_cb.player_id == 2544
    assert back_cb.back_to == "search", "back_to context must be preserved"

    # 4. Trigger back navigation
    card_msg = create_mock_message("placeholder")
    back_query = create_mock_callback(back_to_card_btn.callback_data, message=card_msg)
    await player_module.handle_player_nav_callback(back_query, back_cb)

    card_msg.edit_text.assert_called_once()
    restored_text = card_msg.edit_text.call_args.kwargs["text"]
    assert "LeBron James" in restored_text
