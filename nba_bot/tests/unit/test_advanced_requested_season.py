"""Explicit season callbacks must never silently render another period."""
from inspect import unwrap
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import bot.players.handlers as player
from bot.players.keyboards import PlayerNavCallback
from bot.schemas.stats import PlayerAdvancedStatsDTO, PlayerBioDTO, PlayerSeasonStatsDTO


@pytest.mark.asyncio
@pytest.mark.parametrize("available", [True, False])
async def test_explicit_advanced_season_is_honored_even_when_missing(monkeypatch, available):
    period = "2015-16"
    reader = SimpleNamespace(
        get_player_bio=AsyncMock(return_value=PlayerBioDTO(
            player_id=2544, name="LeBron James", photo_url="https://example.com/player.png")),
        get_season_detail=AsyncMock(return_value=PlayerSeasonStatsDTO(
            season=period, gp=76, pts_per_game=25.3) if available else None),
        get_advanced_stats=AsyncMock(return_value=PlayerAdvancedStatsDTO(
            season=period) if available else None),
        get_current_season_stats=AsyncMock(side_effect=AssertionError("Wrong period")),
        get_seasons_list=AsyncMock(side_effect=AssertionError("Must not replace requested season")),
    )
    edit = AsyncMock()
    monkeypatch.setattr(player, "safe_edit_content", edit)
    data = PlayerNavCallback(player_id=2544, action="advanced", sub_key=period)
    await unwrap(player.handle_player_nav_callback)(
        SimpleNamespace(message=object()), data,
        services=SimpleNamespace(players=reader),
    )
    reader.get_season_detail.assert_awaited_once_with(2544, period)
    reader.get_advanced_stats.assert_awaited_once_with(2544, season=period)
    reader.get_current_season_stats.assert_not_awaited()
    reader.get_seasons_list.assert_not_awaited()
    assert edit.await_count == 1
    assert period in edit.call_args.args[1]
