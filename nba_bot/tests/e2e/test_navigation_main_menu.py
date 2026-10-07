"""E2E and Integration tests for Global Main Menu Navigation and Glossary ORTG/DRTG routing."""
import pytest
from unittest.mock import AsyncMock

from bot.analytics.glossary import get_metric_explanation
from bot.handlers.archive import callback_arch_global_menu
from bot.handlers.common import handle_callback_main_menu
from bot.handlers.glossary import (
    handle_glossary_callback,
    handle_glossary_raw_callback,
)
from bot.keyboards.glossary import GlossaryNavCallback, get_glossary_overview_kb
from bot.keyboards.scoreboard import get_scoreboard_kb
from bot.schemas.scoreboard import GameScoreEntryDTO, GameStatus, ScoreboardDTO
from tests.conftest import create_mock_callback, create_mock_message


@pytest.mark.asyncio
async def test_main_menu_callback_from_scoreboard():
    """Verify clicking '🏠 Главное меню' on Scoreboard triggers return to main menu."""
    games = [
        GameScoreEntryDTO(
            game_id="0022400001",
            home_team_id=1610612738,
            home_team_name="Boston Celtics",
            home_team_tri="BOS",
            home_score=110,
            away_team_id=1610612752,
            away_team_name="New York Knicks",
            away_team_tri="NYK",
            away_score=102,
            status=GameStatus.FINAL,
        )
    ]
    scoreboard = ScoreboardDTO(date_str="2025-01-15", games=games)
    kb = get_scoreboard_kb(scoreboard=scoreboard)
    # Find the main menu button
    btn_main = None
    for row in kb.inline_keyboard:
        for btn in row:
            if "Главное меню" in btn.text:
                btn_main = btn
                break
    assert btn_main is not None
    assert btn_main.callback_data == "nav:main_menu"

    # Simulate callback
    cb = create_mock_callback(btn_main.callback_data)
    state_mock = AsyncMock()
    await handle_callback_main_menu(cb, state=state_mock)

    assert cb.answer.called
    assert state_mock.clear.called
    assert cb.message.answer.called
    sent_text = cb.message.answer.call_args[0][0]
    assert "Добро пожаловать в NBA Stats Bot" in sent_text
    reply_kb = cb.message.answer.call_args.kwargs.get("reply_markup")
    assert reply_kb is not None


@pytest.mark.asyncio
async def test_main_menu_callback_from_glossary():
    """Verify clicking '🏠 Главное меню' from glossary navigates to main menu."""
    kb = get_glossary_overview_kb()
    btn_main = None
    for row in kb.inline_keyboard:
        for btn in row:
            if "Главное меню" in btn.text:
                btn_main = btn
                break
    assert btn_main is not None
    assert btn_main.callback_data == "nav:main_menu"

    cb = create_mock_callback(btn_main.callback_data)
    state_mock = AsyncMock()
    await handle_callback_main_menu(cb, state=state_mock)

    assert cb.answer.called
    assert state_mock.clear.called
    assert cb.message.answer.called
    sent_text = cb.message.answer.call_args[0][0]
    assert "Добро пожаловать в NBA Stats Bot" in sent_text


@pytest.mark.asyncio
async def test_main_menu_callback_from_archive():
    """Verify clicking '🏠 Главное меню' from archive returns to main menu."""
    cb = create_mock_callback("nav:main_menu")
    await callback_arch_global_menu(cb)

    assert cb.answer.called
    assert cb.message.answer.called
    reply_markup = cb.message.answer.call_args.kwargs.get("reply_markup")
    assert reply_markup is not None


@pytest.mark.asyncio
async def test_glossary_ortg_drtg_safe_callback_routing():
    """Verify ORTG/DRTG metric can be safely opened via ORTG_DRTG slug callback."""
    # 1. In overview keyboard, verify ORTG_DRTG is used as safe code
    kb = get_glossary_overview_kb()
    ortg_btn = None
    for row in kb.inline_keyboard:
        for btn in row:
            if "ORTG/DRTG" in btn.text:
                ortg_btn = btn
                break
    assert ortg_btn is not None
    # Ensure slash is replaced with underscore in callback data payload
    assert "ORTG_DRTG" in ortg_btn.callback_data
    assert "ORTG/DRTG" not in ortg_btn.callback_data

    # 2. Test GlossaryNavCallback handler
    cb_data = GlossaryNavCallback(action="detail", code="ORTG_DRTG")
    cb = create_mock_callback(cb_data.pack())

    await handle_glossary_callback(cb, cb_data)

    assert cb.answer.called
    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    assert edit_mock.called
    text = edit_mock.call_args.kwargs.get("text") or ""
    assert "Offensive &amp; Defensive Rating" in text
    assert "ORTG/DRTG" in text
    assert "100 * (PTS / Possessions)" in text


@pytest.mark.asyncio
async def test_glossary_ortg_drtg_raw_callback_routing():
    """Verify raw callback glossary:ORTG_DRTG correctly displays the metric."""
    cb = create_mock_callback("glossary:ORTG_DRTG")
    await handle_glossary_raw_callback(cb)

    assert cb.answer.called
    assert cb.message.edit_text.called
    text = cb.message.edit_text.call_args.kwargs.get("text") or ""
    assert "Offensive &amp; Defensive Rating" in text
    assert "ORTG/DRTG" in text


@pytest.mark.asyncio
async def test_main_menu_callback_resets_fsm_state():
    """Verify handle_callback_main_menu completely clears active FSM state."""
    cb = create_mock_callback("to_main_menu")
    mock_state = AsyncMock()
    await handle_callback_main_menu(cb, state=mock_state)

    assert mock_state.clear.called
    assert cb.answer.called
    assert cb.message.answer.called


@pytest.mark.asyncio
async def test_main_menu_callback_preserves_favorite_team_button():
    """Verify returning to main menu via callback preserves the ⭐ Мой клуб (BOS) button."""
    from bot.database.repositories.user_preference_repository import UserPreferenceRepository
    from bot.schemas.user_preference import UserPreferenceDTO

    user_id = 777123
    UserPreferenceRepository._cache[user_id] = UserPreferenceDTO(
        user_id=user_id,
        favorite_team_id=1610612738,  # BOS
        tz_offset_hours=3,
    )

    cb = create_mock_callback("to_main_menu", user_id=user_id)

    await handle_callback_main_menu(cb)

    assert cb.message.answer.called
    reply_markup = cb.message.answer.call_args.kwargs.get("reply_markup")
    assert reply_markup is not None

    btn_texts = [btn.text for row in reply_markup.keyboard for btn in row if hasattr(btn, "text")]
    assert any("⭐ Мой клуб (BOS)" in text for text in btn_texts)


@pytest.mark.asyncio
async def test_archive_global_menu_callback_preserves_favorite_team_button():
    """Verify returning to main menu from archive preserves the ⭐ Мой клуб (LAL) button."""
    from bot.database.repositories.user_preference_repository import UserPreferenceRepository
    from bot.schemas.user_preference import UserPreferenceDTO

    user_id = 888123
    UserPreferenceRepository._cache[user_id] = UserPreferenceDTO(
        user_id=user_id,
        favorite_team_id=1610612747,  # LAL
        tz_offset_hours=3,
    )

    cb = create_mock_callback("nav:main_menu", user_id=user_id)

    await callback_arch_global_menu(cb)

    assert cb.message.answer.called
    reply_markup = cb.message.answer.call_args.kwargs.get("reply_markup")
    assert reply_markup is not None

    btn_texts = [btn.text for row in reply_markup.keyboard for btn in row if hasattr(btn, "text")]
    assert any("⭐ Мой клуб (LAL)" in text for text in btn_texts)


@pytest.mark.asyncio
async def test_get_main_menu_kb_resolver():
    """Verify get_main_menu_kb resolves user_id and builds correct button."""
    from bot.database.repositories.user_preference_repository import UserPreferenceRepository
    from bot.schemas.user_preference import UserPreferenceDTO
    from bot.keyboards.common import get_main_menu_kb

    user_id = 999123
    UserPreferenceRepository._cache[user_id] = UserPreferenceDTO(
        user_id=user_id,
        favorite_team_id=1610612744,  # GSW
        tz_offset_hours=3,
    )

    kb = await get_main_menu_kb(user_id=user_id)
    btn_texts = [btn.text for row in kb.keyboard for btn in row if hasattr(btn, "text")]
    assert any("⭐ Мой клуб (GSW)" in text for text in btn_texts)


@pytest.mark.asyncio
async def test_player_card_menu_preserves_favorite_team_button():
    """Verify navigating back to main menu from player card preserves ⭐ Мой клуб (BOS)."""
    from bot.database.repositories.user_preference_repository import UserPreferenceRepository
    from bot.schemas.user_preference import UserPreferenceDTO
    from bot.handlers.player import handle_player_nav_callback
    from bot.keyboards.player import PlayerNavCallback

    user_id = 3001
    UserPreferenceRepository._cache[user_id] = UserPreferenceDTO(
        user_id=user_id,
        favorite_team_id=1610612738,  # BOS
        tz_offset_hours=3,
    )

    cb_data = PlayerNavCallback(player_id=2544, action="menu")
    cb = create_mock_callback(cb_data.pack(), user_id=user_id)
    mock_state = AsyncMock()

    await handle_player_nav_callback(cb, cb_data, state=mock_state)

    assert cb.answer.called
    assert mock_state.clear.called
    assert cb.message.answer.called
    sent_text = cb.message.answer.call_args[0][0]
    assert "Главное меню" in sent_text
    reply_markup = cb.message.answer.call_args.kwargs.get("reply_markup")
    assert reply_markup is not None
    btn_texts = [btn.text for row in reply_markup.keyboard for btn in row if hasattr(btn, "text")]
    assert any("⭐ Мой клуб (BOS)" in text for text in btn_texts)


@pytest.mark.asyncio
async def test_teams_hub_menu_preserves_favorite_team_button():
    """Verify navigating back to main menu from teams hub preserves ⭐ Мой клуб (BOS)."""
    from bot.database.repositories.user_preference_repository import UserPreferenceRepository
    from bot.schemas.user_preference import UserPreferenceDTO
    from bot.handlers.team import callback_main_menu

    user_id = 3002
    UserPreferenceRepository._cache[user_id] = UserPreferenceDTO(
        user_id=user_id,
        favorite_team_id=1610612738,  # BOS
        tz_offset_hours=3,
    )

    cb = create_mock_callback("team:1610612738:menu:East:1", user_id=user_id)
    mock_state = AsyncMock()

    await callback_main_menu(cb, state=mock_state)

    assert cb.answer.called
    assert mock_state.clear.called
    assert cb.message.answer.called
    reply_markup = cb.message.answer.call_args.kwargs.get("reply_markup")
    assert reply_markup is not None
    btn_texts = [btn.text for row in reply_markup.keyboard for btn in row if hasattr(btn, "text")]
    assert any("⭐ Мой клуб (BOS)" in text for text in btn_texts)


@pytest.mark.asyncio
async def test_cmd_start_preserves_favorite_team_button():
    """Verify /start command sends keyboard with ⭐ Мой клуб (BOS) for configured user."""
    from bot.database.repositories.user_preference_repository import UserPreferenceRepository
    from bot.schemas.user_preference import UserPreferenceDTO
    from bot.handlers.common import handle_cmd_start

    user_id = 3003
    UserPreferenceRepository._cache[user_id] = UserPreferenceDTO(
        user_id=user_id,
        favorite_team_id=1610612738,  # BOS
        tz_offset_hours=3,
    )

    msg = create_mock_message("/start", user_id=user_id)
    await handle_cmd_start(msg)

    assert msg.answer.called
    reply_markup = msg.answer.call_args.kwargs.get("reply_markup")
    assert reply_markup is not None
    btn_texts = [btn.text for row in reply_markup.keyboard for btn in row if hasattr(btn, "text")]
    assert any("⭐ Мой клуб (BOS)" in text for text in btn_texts)


@pytest.mark.asyncio
async def test_compare_flow_exit_preserves_favorite_team_button():
    """Verify exiting compare player 2 input via 'Главное меню' preserves ⭐ Мой клуб (BOS)."""
    from bot.database.repositories.user_preference_repository import UserPreferenceRepository
    from bot.schemas.user_preference import UserPreferenceDTO
    from bot.handlers.compare import handle_second_player_input

    user_id = 3004
    UserPreferenceRepository._cache[user_id] = UserPreferenceDTO(
        user_id=user_id,
        favorite_team_id=1610612738,  # BOS
        tz_offset_hours=3,
    )

    msg = create_mock_message("Главное меню", user_id=user_id)
    mock_state = AsyncMock()

    await handle_second_player_input(msg, state=mock_state)

    assert mock_state.clear.called
    assert msg.answer.called
    reply_markup = msg.answer.call_args.kwargs.get("reply_markup")
    assert reply_markup is not None
    btn_texts = [btn.text for row in reply_markup.keyboard for btn in row if hasattr(btn, "text")]
    assert any("⭐ Мой клуб (BOS)" in text for text in btn_texts)

