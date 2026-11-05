"""End-to-End (E2E) tests for the 5-branch player card interactive navigation."""
from datetime import date

import pytest
from aiogram.types import InlineKeyboardMarkup
from unittest.mock import AsyncMock

import bot.players.handlers as player_module
from bot.database.models import PlayerSeasonMissedGames
from bot.keyboards import PlayerNavCallback
from bot.services.base_stats_provider import StatsServiceUnavailableError
from tests.conftest import (
    MockStatsProvider,
    create_mock_callback,
    create_mock_message,
)
from bot.database.repositories.season_roster import SeasonRosterRepository
from bot.schemas.team import TeamSeasonAppearanceDTO


@pytest.fixture(autouse=True)
def inject_mock_stats_provider(monkeypatch):
    """Inject predictable MockStatsProvider into player handler for E2E tests."""
    original_provider = player_module.stats_provider
    mock_prov = MockStatsProvider()
    player_module.stats_provider = mock_prov
    yield mock_prov
    player_module.stats_provider = original_provider


@pytest.mark.asyncio
async def test_e2e_player_card_primary_view_active():
    """E2E Test: Requesting main card for active player (LeBron James, 2544) renders bio and zero-payload photo."""
    message = create_mock_message("placeholder")

    await player_module.send_player_card(message, player_id=2544, is_edit=False)

    message.answer.assert_called_once()
    kwargs = message.answer.call_args.kwargs
    assert "https://cdn.nba.com/headshots/nba/latest/1040x760/2544.png" in kwargs["text"]
    assert "LeBron James" in kwargs["text"]
    assert "Текущий сезон" in kwargs["text"]
    assert isinstance(kwargs["reply_markup"], InlineKeyboardMarkup)
    assert kwargs.get("link_preview_options") is not None


@pytest.mark.asyncio
async def test_e2e_player_card_primary_view_retired():
    """E2E Test: Requesting main card for retired player (Grant Hill, 255) renders career totals."""
    message = create_mock_message("placeholder")

    await player_module.send_player_card(message, player_id=255, is_edit=False)

    message.answer.assert_called_once()
    text = message.answer.call_args.kwargs["text"]
    assert "Grant Hill" in text
    assert "Завершил карьеру" in text
    assert message.answer.call_args.kwargs.get("link_preview_options") is not None


@pytest.mark.asyncio
async def test_e2e_branch_1_current_season():
    """E2E Test: Clicking 'Текущий сезон' renders per-game stats for current year."""
    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="current")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await player_module.handle_player_nav_callback(callback, cb_data)

    chat_msg.edit_text.assert_called_once()
    text = chat_msg.edit_text.call_args.kwargs["text"]
    assert "Сезон 2024-25" in text
    assert "Очки (PTS): <b>24.8</b>" in text
    assert "34.5" in text


@pytest.mark.asyncio
async def test_e2e_branch_2_career_totals():
    """E2E Test: Clicking 'Карьера' renders totals and per-game career averages."""
    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="career")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await player_module.handle_player_nav_callback(callback, cb_data)

    chat_msg.edit_text.assert_called_once()
    text = chat_msg.edit_text.call_args.kwargs["text"]
    assert "Статистика за всю карьеру: LeBron James" in text
    assert "40,000" in text
    assert "27.1" in text


@pytest.mark.asyncio
async def test_e2e_branch_3_seasons_list_and_detail():
    """E2E Test: Clicking 'Сезоны' renders seasons grid, and clicking a season renders detail."""
    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="seasons", page=1)
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    # 1. Open seasons menu
    await player_module.handle_player_nav_callback(callback, cb_data)
    chat_msg.edit_text.assert_called_once()
    text = chat_msg.edit_text.call_args.kwargs["text"]
    kb = chat_msg.edit_text.call_args.kwargs["reply_markup"]
    assert "Карьерные сезоны" in text
    assert any("2012-13" in btn.text for row in kb.inline_keyboard for btn in row)

    # 2. Select specific season (2012-13)
    chat_msg.edit_text.reset_mock()
    cb_data_detail = PlayerNavCallback(player_id=2544, action="season_detail", sub_key="2012-13")
    callback_detail = create_mock_callback(cb_data_detail.pack(), message=chat_msg)
    await player_module.handle_player_nav_callback(callback_detail, cb_data_detail)

    chat_msg.edit_text.assert_called_once()
    detail_text = chat_msg.edit_text.call_args.kwargs["text"]
    assert "Сезон 2012-13" in detail_text
    assert "Очки: <b>26</b>" in detail_text


@pytest.mark.asyncio
async def test_missed_games_are_grouped_on_player_card_only(seeded_session):
    seeded_session.add_all([
        PlayerSeasonMissedGames(
            player_id=2544, season="2012-13", phase="regular",
            through=date(2013, 4, 17), missed_games=0, evidence={},
        ),
        PlayerSeasonMissedGames(
            player_id=2544, season="2013-14", phase="playoffs",
            through=date(2014, 6, 15), missed_games=4, evidence={},
        ),
    ])
    await seeded_session.commit()
    message = create_mock_message("placeholder")
    await player_module.send_player_card(message, player_id=2544, session=seeded_session)
    text = message.answer.call_args.kwargs["text"]
    assert "2012-13 · регулярка: 0 (по 17.04.2013) | плей-офф: нет данных" in text
    assert "2013-14 · регулярка: нет данных | плей-офф: 4 (по 15.06.2014)" in text

    data = PlayerNavCallback(player_id=2544, action="season_detail", sub_key="2012-13")
    callback = create_mock_callback(data.pack(), message=message)
    await player_module.handle_player_nav_callback(callback, data, session=seeded_session)
    assert "Пропущенные матчи" not in message.edit_text.call_args.kwargs["text"]


@pytest.mark.asyncio
async def test_local_season_archive_works_without_stats_api(test_session, inject_mock_stats_provider):
    """Historical team splits remain browseable from SQLite when NBA API is unavailable."""
    from datetime import datetime, timezone

    now = datetime(2026, 10, 6, tzinfo=timezone.utc)
    repo = SeasonRosterRepository(test_session)
    rows = [
        TeamSeasonAppearanceDTO(
            season="2022-23", season_type="Regular Season", team_id=1,
            team_name="Atlanta Hawks", team_tri="ATL", player_id=2544,
            player_name="LeBron James", games_played=52, points=520,
            fgm=200, fga=400, ftm=100, fta=120,
            source="test", source_version="1", fetched_at=now, coverage_status="partial",
        ),
        TeamSeasonAppearanceDTO(
            season="2022-23", season_type="Regular Season", team_id=2,
            team_name="Memphis Grizzlies", team_tri="MEM", player_id=2544,
            player_name="LeBron James", games_played=21, points=210,
            fgm=80, fga=160, ftm=40, fta=50,
            source="test", source_version="1", fetched_at=now, coverage_status="partial",
        ),
    ]
    await repo.save_appearances(rows)
    inject_mock_stats_provider.get_seasons_list = AsyncMock(side_effect=RuntimeError("API unavailable"))
    # Provider reads the full season archive first; absent totals leave local
    # participation rows available, without starting a historical API request.
    inject_mock_stats_provider.get_season_detail = AsyncMock(return_value=None)
    inject_mock_stats_provider.get_advanced_stats = AsyncMock(return_value=None)

    message = create_mock_message("placeholder")
    list_data = PlayerNavCallback(player_id=2544, action="seasons")
    await player_module.handle_player_nav_callback(
        create_mock_callback(list_data.pack(), message=message), list_data, session=test_session
    )
    keyboard = message.edit_text.call_args.kwargs["reply_markup"]
    assert any("2022-23 (ATL/MEM)" in button.text for row in keyboard.inline_keyboard for button in row)

    message.edit_text.reset_mock()
    detail_data = PlayerNavCallback(player_id=2544, action="season_detail", sub_key="2022-23", page=5)
    await player_module.handle_player_nav_callback(
        create_mock_callback(detail_data.pack(), message=message), detail_data, session=test_session
    )
    detail = message.edit_text.call_args.kwargs["text"]
    assert "52 игр" in detail and "21 игр" in detail
    assert "730" in detail
    assert "FG 50%" in detail
    assert "FT 83.3%" in detail and "FT 80%" in detail


@pytest.mark.asyncio
async def test_e2e_branch_4_game_log():
    """E2E Test: Clicking 'Game Log' renders formatted boxscore table of recent matches."""
    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="gamelog")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await player_module.handle_player_nav_callback(callback, cb_data)

    chat_msg.edit_text.assert_called_once()
    text = chat_msg.edit_text.call_args.kwargs["text"]
    assert "ПОСЛЕДНИЕ МАТЧИ: LeBron James" in text
    assert "LAL VS GSW" in text
    assert "W (+8)" in text
    assert "🏀 РЕГ" in text


@pytest.mark.asyncio
async def test_e2e_branch_5_advanced_stats():
    """E2E Test: Clicking 'Advanced' renders True Shooting %, Net Rating, and explanations."""
    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="advanced")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await player_module.handle_player_nav_callback(callback, cb_data)

    chat_msg.edit_text.assert_called_once()
    text = chat_msg.edit_text.call_args.kwargs["text"]
    assert "LeBron James" in text and "Влияние" in text
    assert "On/Off" in text
    keyboard = chat_msg.edit_text.call_args.kwargs["reply_markup"]
    assert any("Броски" in button.text for row in keyboard.inline_keyboard for button in row)
    for page, labels in ((2, ("TS%", "eFG%", "3PAr", "FTr")), (3, ("GmSc", "AST/TOV", "Stocks"))):
        data = PlayerNavCallback(player_id=2544, action="season_detail", sub_key="2024-25", page=page)
        await player_module.handle_player_nav_callback(create_mock_callback(data.pack(), message=chat_msg), data)
        text = chat_msg.edit_text.call_args.kwargs["text"]
        assert all(label in text for label in labels)



@pytest.mark.asyncio
async def test_e2e_branch_6_legacy_ai_callback_safe_fallback():
    """E2E Test: Clicking legacy 'ai_insight' safely answers with alert without spinner."""
    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="ai_insight")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await player_module.handle_player_nav_callback(callback, cb_data)

    callback.answer.assert_called_with("Раздел недоступен в этой версии", show_alert=True)
    chat_msg.edit_text.assert_not_called()


@pytest.mark.asyncio
async def test_e2e_back_to_card():
    """E2E Test: Clicking back to card restores primary bio overview."""
    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="card")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await player_module.handle_player_nav_callback(callback, cb_data)

    assert chat_msg.edit_text.called or chat_msg.edit_caption.called
    text = (
        chat_msg.edit_text.call_args.kwargs.get("text")
        if chat_msg.edit_text.called
        else chat_msg.edit_caption.call_args.kwargs.get("caption")
    )
    assert "LeBron James" in text


@pytest.mark.asyncio
async def test_e2e_service_unavailable_graceful_degradation():
    """E2E Test: Network failure returns user-friendly warning instead of crashing."""
    faulty_provider = AsyncMock()
    faulty_provider.get_player_bio.side_effect = StatsServiceUnavailableError(
        "Сервер статистики NBA временно перегружен, попробуйте через пару минут."
    )
    player_module.stats_provider = faulty_provider

    chat_msg = create_mock_message("placeholder")
    cb_data = PlayerNavCallback(player_id=2544, action="current")
    callback = create_mock_callback(cb_data.pack(), message=chat_msg)

    await player_module.handle_player_nav_callback(callback, cb_data)

    callback.message.edit_text.assert_called_once()
    final = callback.message.edit_text.call_args.kwargs
    assert "Не удалось загрузить данные" in final["text"]
    assert final["reply_markup"].inline_keyboard[0][0].text == "🔄 Повторить"
