"""Player navigation exposes tournament context and rejects obsolete retired actions."""
from unittest.mock import AsyncMock

import pytest

import bot.players.handlers as player
from bot.players.keyboards import PlayerNavCallback
from bot.schemas.stats import GameLogEntryDTO, PlayerBioDTO
from bot.schemas.player import PlayerHeaderDTO
from tests.conftest import create_mock_callback, create_mock_message


@pytest.mark.asyncio
async def test_retired_stale_callback_never_requests_games(monkeypatch):
    provider = AsyncMock()
    provider.get_player_bio.return_value = PlayerBioDTO(
        player_id=2544, name="Archived Player", photo_url="", is_active=False)
    provider.get_player_header.return_value = PlayerHeaderDTO(
        player_id=2544, name='Archived Player', is_active=False)
    monkeypatch.setattr(player, "stats_provider", provider)
    message = create_mock_message("old card")
    data = PlayerNavCallback(player_id=2544, action="gamelog")
    await player.handle_player_nav_callback(create_mock_callback(data.pack(), message=message), data)
    provider.get_game_log.assert_not_awaited()
    provider.get_player_bio.assert_not_awaited()
    assert "Сезоны" in message.edit_text.call_args.kwargs["text"]


@pytest.mark.asyncio
async def test_preseason_toggle_requests_and_labels_preseason(monkeypatch):
    provider = AsyncMock()
    provider.get_player_bio.return_value = PlayerBioDTO(
        player_id=2544, name="Active Player", photo_url="", is_active=True)
    provider.get_player_header.return_value = PlayerHeaderDTO(
        player_id=2544, name='Active Player', is_active=True)
    provider.get_game_log.return_value = [GameLogEntryDTO(
        game_id="0012600001", game_date="2026-10-08", matchup="LAL vs. GSW",
        season_id="2026-27", season_type="Pre Season", game_badge="⚡ PRE")]
    monkeypatch.setattr(player, "stats_provider", provider)
    message = create_mock_message("card")
    data = PlayerNavCallback(player_id=2544, action="gamelog", sub_key="preseason")
    await player.handle_player_nav_callback(create_mock_callback(data.pack(), message=message), data)
    provider.get_game_log.assert_awaited_once_with(2544, limit=5, season_type="Pre Season")
    content = message.edit_text.call_args.kwargs
    assert "Предсезонка 2026-27" in content["text"]
    assert "⚡ PRE" in content["text"]
    actions = [PlayerNavCallback.unpack(button.callback_data).sub_key
               for row in content["reply_markup"].inline_keyboard for button in row]
    assert "preseason" in actions and "regular" in actions and "playoffs" in actions
