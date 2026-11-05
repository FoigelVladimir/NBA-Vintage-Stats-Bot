"""Competition isolation and honest transport outcomes for recent-game requests."""
from unittest.mock import AsyncMock

import pytest

from bot.players.keyboards import PlayerNavCallback, get_player_card_kb
from bot.services import nba_api_adapter as module
from bot.services.cache_service import CacheService


def test_latest_games_identify_each_actual_season():
    from bot.players.handlers import format_game_log
    from bot.schemas.stats import GameLogEntryDTO, PlayerBioDTO
    bio = PlayerBioDTO(player_id=2544, name="Active Player", photo_url="", is_active=True)
    entries = [GameLogEntryDTO(game_id=game, game_date=day, matchup="LAL vs. GSW", season_id=season)
               for game, day, season in (("0022600001", "2026-10-22", "2026-27"),
                                         ("0022500001", "2026-04-08", "2025-26"))]
    text = format_game_log(bio, entries)
    assert "сезоны: 2026-27 / 2025-26" in text
    assert "Сезон: 2026-27" in text and "Сезон: 2025-26" in text


@pytest.mark.parametrize("activity, visible", [(True, True), (False, False), (None, True)])
def test_game_log_button_requires_no_confirmed_retirement(activity, visible):
    keyboard = get_player_card_kb(2544, activity)
    # Callback prefix is deliberately discovered from the production factory.
    callback = PlayerNavCallback(player_id=2544, action="gamelog").pack()
    found = any(button.callback_data == callback for row in keyboard.inline_keyboard for button in row)
    assert found is visible


def response(game_id):
    return {"resultSets": [{"name": "PlayerGameLog",
        "headers": ["GAME_ID", "GAME_DATE", "MATCHUP", "PTS", "FG_PCT"],
        "rowSet": [[game_id, "OCT 08, 2026", "LAL vs. GSW", None, None]]}]}


@pytest.fixture
def adapter(monkeypatch):
    instance = module.NBAApiAdapter()
    instance.cache = CacheService()
    monkeypatch.setattr(instance, "_get_local_player_row", lambda _: {"is_active": True})
    monkeypatch.setattr(instance, "_is_player_retired_static", lambda _: False)
    return instance


@pytest.mark.asyncio
async def test_regular_and_preseason_have_distinct_cache_and_preserve_unknowns(adapter, monkeypatch):
    execute = AsyncMock(side_effect=[response("0022600001"), response("0012600001")])
    monkeypatch.setattr(adapter, "_execute_with_resilience", execute)
    regular = await adapter.get_game_log(2544, season="2026-27")
    preseason = await adapter.get_game_log(2544, season="2026-27", season_type="Pre Season")
    assert regular[0].game_id == "0022600001"
    assert preseason[0].game_id == "0012600001"
    assert preseason[0].season_type == "Pre Season"
    assert regular[0].pts is None and regular[0].fg_pct is None
    assert execute.await_count == 2


@pytest.mark.asyncio
async def test_current_season_cache_has_expiry(adapter, monkeypatch):
    monkeypatch.setattr(module, "_current_season_label", lambda: "2026-27")
    monkeypatch.setattr(adapter, "_execute_with_resilience", AsyncMock(return_value=response("0022600001")))
    await adapter.get_game_log(2544, season="2026-27")
    entry = adapter.cache._cache[adapter.cache.build_key(2544, "gamelog", "regular:2026-27")]
    assert entry.expires_at is not None


@pytest.mark.asyncio
async def test_display_limit_does_not_truncate_shared_cache(adapter, monkeypatch):
    payload = response("0022600001")
    payload["resultSets"][0]["rowSet"].append([
        "0022600002", "OCT 07, 2026", "LAL @ GSW", None, None])
    execute = AsyncMock(return_value=payload)
    monkeypatch.setattr(adapter, "_execute_with_resilience", execute)
    assert len(await adapter.get_game_log(2544, limit=1, season="2026-27")) == 1
    assert len(await adapter.get_game_log(2544, limit=5, season="2026-27")) == 2
    execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_transport_failure_does_not_publish_empty_result(adapter, monkeypatch):
    monkeypatch.setattr(adapter, "_execute_with_resilience", AsyncMock(side_effect=TimeoutError("offline")))
    adapter.cache.set = AsyncMock()
    with pytest.raises(TimeoutError):
        await adapter.get_game_log(2544, season="2026-27")
    adapter.cache.set.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("competition, expected", [("Regular Season", "0022600001"),
                                                 ("Pre Season", "0012600001"),
                                                 ("Playoffs", "0042600001")])
async def test_competition_filters_mixed_response(adapter, monkeypatch, competition, expected):
    payload = response("0012600001")
    payload["resultSets"][0]["rowSet"].extend([
        ["0022600001", "OCT 08, 2026", "LAL @ GSW", None, None],
        ["0042600001", "OCT 08, 2026", "LAL @ GSW", None, None],
    ])
    monkeypatch.setattr(adapter, "_execute_with_resilience", AsyncMock(return_value=payload))
    entries = await adapter.get_game_log(2544, season="2026-27", season_type=competition)
    assert [entry.game_id for entry in entries] == [expected]
