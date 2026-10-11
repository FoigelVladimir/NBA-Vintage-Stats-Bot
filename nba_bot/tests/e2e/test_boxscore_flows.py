"""End-to-End tests for Box Score Paginator, team switching, pagination, and player cross-linking."""
import pytest
from unittest.mock import AsyncMock

from bot.handlers.scoreboard import (
    callback_scoreboard_box_score,
    callback_scoreboard_game_detail,
    set_scoreboard_stats_provider,
)
from bot.handlers import player as player_module
from bot.keyboards.scoreboard import (
    BoxScoreNavCallback,
    ScoreboardNavCallback,
)
from bot.keyboards.player import PlayerNavCallback
from tests.conftest import MockStatsProvider, create_mock_callback, create_mock_message
from bot.schemas.scoreboard import GameBoxScoreDTO, TeamBoxScoreDTO


@pytest.fixture(autouse=True)
def setup_stats_providers():
    """Ensure MockStatsProvider is active for all box score E2E tests."""
    mock_provider = MockStatsProvider()
    set_scoreboard_stats_provider(mock_provider)
    player_module.stats_provider = mock_provider
    yield


@pytest.mark.asyncio
async def test_e2e_game_detail_has_boxscore_button_and_opens_home_team():
    """E2E Test: Match detail screen has 'Протокол матча' button which opens home team box score."""
    cb_game = create_mock_callback(
        ScoreboardNavCallback(action="game", date_str="2026-10-24", game_id="0022400101").pack()
    )
    cb_game_data = ScoreboardNavCallback(action="game", date_str="2026-10-24", game_id="0022400101")
    await callback_scoreboard_game_detail(cb_game, cb_game_data)

    assert cb_game.message.edit_text.called
    kwargs = cb_game.message.edit_text.call_args.kwargs
    kb = kwargs.get("reply_markup")
    assert kb is not None

    # Verify '📊 Протокол матча (Box Score)' button is present in row 0
    box_btn = next(button for row in kb.inline_keyboard for button in row if "Протокол матча" in button.text)
    assert "Протокол матча" in box_btn.text
    cb_box_data = BoxScoreNavCallback.unpack(box_btn.callback_data)
    assert cb_box_data.game_id == "0022400101"
    assert cb_box_data.team_side == "home"

    # Now simulate user clicking the 'Протокол матча' button
    cb_click = create_mock_callback(box_btn.callback_data)
    await callback_scoreboard_box_score(cb_click, cb_box_data)

    assert cb_click.answer.called
    assert cb_click.message.edit_text.called
    box_kwargs = cb_click.message.edit_text.call_args.kwargs
    box_text = box_kwargs.get("text", "")
    assert "<pre>" in box_text
    assert "Los Angeles" in box_text
    assert "(LAL) — 104" in box_text
    assert "L.James" in box_text
    assert "A.Davis" in box_text


@pytest.mark.asyncio
async def test_e2e_boxscore_toggle_to_away_team():
    """E2E Test: User clicks visitor team button to switch to away club protocol."""
    cb_data = BoxScoreNavCallback(game_id="0022400101", team_side="away", page=1)
    cb = create_mock_callback(cb_data.pack())

    await callback_scoreboard_box_score(cb, cb_data)

    assert cb.answer.called
    assert cb.message.edit_text.called
    kwargs = cb.message.edit_text.call_args.kwargs
    box_text = kwargs.get("text", "")
    assert "<pre>" in box_text
    assert "Boston Celtics (BOS) — 108" in box_text
    assert "J.Tatum" in box_text
    assert "J.Brown" in box_text

    # Verify keyboard shows active away team marker
    kb = kwargs.get("reply_markup")
    assert kb is not None
    team_row = kb.inline_keyboard[0]
    assert "🔹 BOS (Гости)" in team_row[1].text


@pytest.mark.asyncio
async def test_e2e_boxscore_pagination_flow():
    """E2E Test: User clicks [След ▶️] to paginate from starters to bench players."""
    # Page 2 for Boston Celtics
    cb_data_p2 = BoxScoreNavCallback(game_id="0022400101", team_side="away", page=2)
    cb = create_mock_callback(cb_data_p2.pack())

    await callback_scoreboard_box_score(cb, cb_data_p2)

    assert cb.message.edit_text.called
    kwargs = cb.message.edit_text.call_args.kwargs
    box_text = kwargs.get("text", "")
    assert "Стр. 2/3" in box_text
    assert "P.Pritcha" in box_text or "P.Pritch" in box_text
    assert "A.Horfor" in box_text

    # Page 3 showing DNP reserve players
    cb_data_p3 = BoxScoreNavCallback(game_id="0022400101", team_side="away", page=3)
    cb3 = create_mock_callback(cb_data_p3.pack())
    await callback_scoreboard_box_score(cb3, cb_data_p3)

    box_text3 = cb3.message.edit_text.call_args.kwargs.get("text", "")
    assert "Стр. 3/3" in box_text3
    assert "DNP" in box_text3


@pytest.mark.asyncio
async def test_e2e_boxscore_scheduled_game_alert():
    """E2E Test: Clicking box score on an unstarted match triggers notification alert."""
    # Game 0022400103 is scheduled
    cb_data = BoxScoreNavCallback(game_id="0022400103", team_side="home", page=1)
    cb = create_mock_callback(cb_data.pack())

    await callback_scoreboard_box_score(cb, cb_data)

    assert cb.answer.called
    cb.answer.assert_awaited_once_with()
    assert "⏳ Протокол матча будет доступен после начала игры." in cb.message.edit_text.call_args.kwargs["text"]
    assert "Повторить" in str(cb.message.edit_text.call_args.kwargs["reply_markup"])


@pytest.mark.asyncio
async def test_empty_final_boxscore_does_not_claim_game_is_live():
    """An empty final protocol must not be presented as an in-progress game."""
    provider = MockStatsProvider()
    empty_home = TeamBoxScoreDTO(
        game_id="0012600004", team_id=1610612737, team_name="Atlanta Hawks",
        team_tri="ATL", is_home=True, total_score=0, all_players=[],
    )
    empty_away = TeamBoxScoreDTO(
        game_id="0012600004", team_id=1610612763, team_name="Memphis Grizzlies",
        team_tri="MEM", is_home=False, total_score=0, all_players=[],
    )
    provider.get_game_box_score = AsyncMock(return_value=GameBoxScoreDTO(
        game_id="0012600004", game_date="2026-10-05", status="final",
        home_team=empty_home, away_team=empty_away,
    ))
    set_scoreboard_stats_provider(provider)

    data = BoxScoreNavCallback(game_id="0012600004", team_side="home", page=1)
    callback = create_mock_callback(data.pack())
    await callback_scoreboard_box_score(callback, data)

    text = callback.message.edit_text.call_args.kwargs["text"]
    assert "Матч завершён" in text
    assert "Матч идёт" not in text


@pytest.mark.asyncio
async def test_e2e_boxscore_cross_linking_and_context_return():
    """E2E Test: Click player in box score -> open player card -> click '⬅️ В протокол матча' -> return to exact page."""
    # 1. From box score, get player button
    cb_data = BoxScoreNavCallback(game_id="0022400101", team_side="away", page=1)
    cb = create_mock_callback(cb_data.pack())
    await callback_scoreboard_box_score(cb, cb_data)

    kb = cb.message.edit_text.call_args.kwargs["reply_markup"]
    # Row 2 is paginator, Row 3 has player buttons
    player_btn = kb.inline_keyboard[2][0]
    assert "J.Tatum" in player_btn.text
    pnav_data = PlayerNavCallback.unpack(player_btn.callback_data)
    assert pnav_data.action == "card"
    assert pnav_data.player_id == 1628369
    assert pnav_data.back_to == "boxscore_0022400101_away_1"

    # 2. Open player card with this back_to context
    chat_msg = create_mock_message("placeholder")
    chat_msg.photo = ["mock_photo"]
    cb_player = create_mock_callback(pnav_data.pack(), message=chat_msg)
    await player_module.handle_player_nav_callback(cb_player, pnav_data)

    assert chat_msg.edit_text.called or chat_msg.edit_caption.called
    caption_kb = (
        chat_msg.edit_text.call_args.kwargs.get("reply_markup")
        if chat_msg.edit_text.called
        else chat_msg.edit_caption.call_args.kwargs.get("reply_markup")
    )
    assert caption_kb is not None

    # Verify context back button: [ ⬅️ В протокол матча ]
    back_row = caption_kb.inline_keyboard[-1]
    back_btn = back_row[0]
    assert back_btn.text == "⬅️ В протокол матча"

    # 3. Click return button and verify it returns to exact team and page
    return_cb_data = BoxScoreNavCallback.unpack(back_btn.callback_data)
    assert return_cb_data.game_id == "0022400101"
    assert return_cb_data.team_side == "away"
    assert return_cb_data.page == 1

    cb_return = create_mock_callback(back_btn.callback_data)
    await callback_scoreboard_box_score(cb_return, return_cb_data)

    restored_text = cb_return.message.edit_text.call_args.kwargs["text"]
    assert "Boston Celtics (BOS) — 108" in restored_text
    assert "J.Tatum" in restored_text


@pytest.mark.asyncio
async def test_e2e_boxscore_navigation_main_menu_and_back_to_game():
    """E2E Test: Verify navigation buttons [⬅️ В карточку матча] and [🏠 Главное меню]."""
    cb_data = BoxScoreNavCallback(game_id="0022400101", team_side="home", page=1)
    cb = create_mock_callback(cb_data.pack())
    await callback_scoreboard_box_score(cb, cb_data)

    kb = cb.message.edit_text.call_args.kwargs["reply_markup"]
    nav_row = kb.inline_keyboard[-1]

    back_to_game_btn = nav_row[0]
    main_menu_btn = nav_row[1]

    assert back_to_game_btn.text == "⬅️ В карточку матча"
    sb_data = ScoreboardNavCallback.unpack(back_to_game_btn.callback_data)
    assert sb_data.action == "game"
    assert sb_data.game_id == "0022400101"

    assert main_menu_btn.text == "🏠 Главное меню"
    assert main_menu_btn.callback_data == "nav:main_menu"
