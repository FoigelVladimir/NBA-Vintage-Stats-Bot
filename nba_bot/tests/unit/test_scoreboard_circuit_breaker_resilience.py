"""Unit tests for Scoreboard Circuit Breaker resilience and offline-first graceful degradation."""
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock
from aiogram.exceptions import TelegramBadRequest
import pytest

from bot.handlers.scoreboard import (
    callback_scoreboard_nav,
    cmd_scoreboard,
    set_scoreboard_stats_provider,
)
from bot.keyboards.scoreboard import ScoreboardNavCallback
from bot.schemas.scoreboard import GameScoreEntryDTO, GameStatus, ScoreboardDTO
from bot.services.base_stats_provider import StatsServiceUnavailableError


@pytest.mark.asyncio
async def test_cmd_scoreboard_circuit_breaker_open_graceful_degradation():
    """Verify that when Circuit Breaker is OPEN, cmd_scoreboard never sends error spam and displays valid fallback grid."""
    mock_provider = AsyncMock()
    mock_provider.get_scoreboard.side_effect = StatsServiceUnavailableError("Circuit Breaker OPEN (fast-fail)")
    set_scoreboard_stats_provider(mock_provider)

    message = AsyncMock()
    message.text = "/games"

    await cmd_scoreboard(message)

    assert message.answer.called
    call_args = message.answer.call_args
    sent_text = call_args[0][0] if call_args[0] else call_args.kwargs.get("text", "")
    reply_markup = call_args.kwargs.get("reply_markup")

    # 1. Monospace pre block present
    assert "<pre>" in sent_text
    assert "</pre>" in sent_text

    # 2. Informative status without error spam
    assert "│ 📅 МАТЧИ НА СЕГОДНЯ (МСК) │" in sent_text
    assert "──────────────────────────" in sent_text
    assert "Не удалось загрузить расписание NBA. Отсутствие матчей не подтверждено." in sent_text
    assert "перегружен" not in sent_text
    assert "Матчи еще не начались" not in sent_text

    # 3. Inline date navigator and main menu intact
    assert reply_markup is not None
    button_texts = [btn.text for row in reply_markup.inline_keyboard for btn in row]
    assert any("Вчера" in t for t in button_texts)
    assert any("Обновить" in t for t in button_texts)
    assert any("Завтра" in t for t in button_texts)
    assert any("Главное меню" in t for t in button_texts)


@pytest.mark.asyncio
async def test_callback_scoreboard_nav_circuit_breaker_open_graceful_degradation():
    """Verify that date navigation and refresh under tripped Circuit Breaker degrade gracefully without crash."""
    mock_provider = AsyncMock()
    mock_provider.get_scoreboard.side_effect = StatsServiceUnavailableError("Circuit Breaker OPEN")
    set_scoreboard_stats_provider(mock_provider)

    callback = AsyncMock()
    callback.message = AsyncMock()
    callback.message.photo = None

    cb_data = ScoreboardNavCallback(action="date", date_str="2026-10-04")
    await callback_scoreboard_nav(callback, cb_data)

    assert callback.message.edit_text.called
    call_args = callback.message.edit_text.call_args
    edited_text = call_args[0][0] if call_args[0] else call_args.kwargs.get("text", "")
    reply_markup = call_args.kwargs.get("reply_markup")

    assert "Не удалось загрузить расписание NBA. Отсутствие матчей не подтверждено." in edited_text
    assert reply_markup is not None
    button_texts = [btn.text for row in reply_markup.inline_keyboard for btn in row]
    assert any("Обновить" in t for t in button_texts)
    assert any("Главное меню" in t for t in button_texts)


@pytest.mark.asyncio
async def test_callback_scoreboard_refresh_unmodified_soft_toast():
    """Verify that clicking [ 🔄 Обновить ] when scoreboard content is unchanged produces soft toast."""
    mock_provider = AsyncMock()
    mock_provider.get_scoreboard.side_effect = StatsServiceUnavailableError("Circuit Breaker OPEN")
    set_scoreboard_stats_provider(mock_provider)

    callback = AsyncMock()
    callback.message = AsyncMock()
    callback.message.photo = None
    callback.message.edit_text.side_effect = TelegramBadRequest(
        method="editMessageText",
        message="Bad Request: message is not modified",
    )

    cb_data = ScoreboardNavCallback(action="refresh", date_str="2026-10-04")
    await callback_scoreboard_nav(callback, cb_data)

    callback.answer.assert_called_with("Запрошено обновление; показан доступный срез.", show_alert=False)


@pytest.mark.asyncio
async def test_scoreboard_normal_rendering_when_healthy():
    """Verify that healthy scoreboard with games renders full interactive game list and live header."""
    mock_game = GameScoreEntryDTO(
        game_id="0022600001",
        home_team_id=1610612738,
        home_team_name="Boston Celtics",
        home_team_tri="BOS",
        home_score=108,
        away_team_id=1610612747,
        away_team_name="Los Angeles Lakers",
        away_team_tri="LAL",
        away_score=104,
        status=GameStatus.FINAL,
        game_clock="Final",
        start_time_msk="03:00 МСК",
    )
    healthy_sb = ScoreboardDTO(date_str="2026-10-04", games=[mock_game], total_games=1)
    mock_provider = AsyncMock()
    mock_provider.get_scoreboard.return_value = healthy_sb
    set_scoreboard_stats_provider(mock_provider)

    message = AsyncMock()
    message.text = "/games"

    await cmd_scoreboard(message)

    assert message.answer.called
    call_args = message.answer.call_args
    sent_text = call_args[0][0] if call_args[0] else call_args.kwargs.get("text", "")
    reply_markup = call_args.kwargs.get("reply_markup")

    assert "BOS" in sent_text
    assert "LAL" in sent_text
    assert reply_markup is not None
    button_texts = [btn.text for row in reply_markup.inline_keyboard for btn in row]
    assert any("BOS 108 - 104 LAL" in t or "108" in t for t in button_texts)
