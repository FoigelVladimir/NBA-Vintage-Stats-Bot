"""Source → cache → callback regressions for an in-progress game."""
from unittest.mock import AsyncMock, MagicMock

import pytest

from bot.handlers import scoreboard
from bot.keyboards.scoreboard import BoxScoreNavCallback
from bot.schemas.scoreboard import (
    BoxScorePlayerItemDTO, GameBoxScoreDTO, GameScoreEntryDTO, GameStatus,
    ScoreboardDTO, TeamBoxScoreDTO,
)
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.cache_service import CacheService
from bot.services.nba_api_adapter import NBAApiAdapter


GAME_ID = "0012600001"


def box(status: str, *, players: bool = False) -> GameBoxScoreDTO:
    player = BoxScorePlayerItemDTO(
        player_id=1, player_name="Real Player", minutes="12:00", pts=8,
        is_starter=True,
    )
    return GameBoxScoreDTO(
        game_id=GAME_ID, game_date="2026-10-06", status=status,
        home_team=TeamBoxScoreDTO(
            game_id=GAME_ID, team_id=1, team_name="Home", team_tri="HOM",
            is_home=True, total_score=8 if players else 0,
            starters=[player] if players else [],
            all_players=[player] if players else [],
        ),
        away_team=TeamBoxScoreDTO(
            game_id=GAME_ID, team_id=2, team_name="Away", team_tri="AWY",
            is_home=False, total_score=0,
        ),
    )


@pytest.mark.asyncio
async def test_scheduled_cache_refreshes_after_ttl(monkeypatch):
    import bot.services.cache_service as cache_module

    clock = [1000.0]
    monkeypatch.setattr(cache_module.time, "time", lambda: clock[0])
    adapter = NBAApiAdapter(live_source_mode="cdn_primary")
    adapter.cache = CacheService()
    adapter._fetch_nba_web_box_score = AsyncMock(side_effect=[box("scheduled"), box("live", players=True)])
    adapter._fetch_traditional_box_score = AsyncMock(return_value=box("scheduled"))

    assert (await adapter.get_game_box_score(GAME_ID)).status == "scheduled"
    clock[0] += 5
    assert (await adapter.get_game_box_score(GAME_ID)).status == "scheduled"
    assert adapter._fetch_nba_web_box_score.await_count == 1
    clock[0] += 6
    refreshed = await adapter.get_game_box_score(GAME_ID)
    assert refreshed.status == "live"
    assert refreshed.home_team.all_players[0].pts == 8
    assert adapter._fetch_nba_web_box_score.await_count == 2


@pytest.mark.asyncio
async def test_partial_live_response_does_not_mask_later_player_stats(monkeypatch):
    import bot.services.cache_service as cache_module

    clock = [1000.0]
    monkeypatch.setattr(cache_module.time, "time", lambda: clock[0])
    adapter = NBAApiAdapter(live_source_mode="cdn_primary")
    adapter.cache = CacheService()
    adapter._fetch_nba_web_box_score = AsyncMock(side_effect=[StatsServiceUnavailableError("source not ready"), box("live", players=True)])
    adapter._fetch_traditional_box_score = AsyncMock(
        side_effect=StatsServiceUnavailableError("source timeout")
    )

    with pytest.raises(StatsServiceUnavailableError):
        await adapter.get_game_box_score(GAME_ID)
    clock[0] += 11
    second = await adapter.get_game_box_score(GAME_ID)
    assert second.home_team.all_players[0].pts == 8


@pytest.mark.asyncio
async def test_stale_live_snapshot_keeps_real_timestamp(monkeypatch):
    import bot.services.cache_service as cache_module

    clock = [1000.0]
    monkeypatch.setattr(cache_module.time, "time", lambda: clock[0])
    adapter = NBAApiAdapter(live_source_mode="cdn_primary")
    adapter.cache = CacheService()
    adapter._fetch_nba_web_box_score = AsyncMock(side_effect=[box("live", players=True), StatsServiceUnavailableError("source timeout")])
    adapter._fetch_traditional_box_score = AsyncMock(
        side_effect=StatsServiceUnavailableError("source timeout")
    )

    first = await adapter.get_game_box_score(GAME_ID)
    clock[0] += 61
    second = await adapter.get_game_box_score(GAME_ID)
    assert second.is_stale is True
    assert second.fetched_at == first.fetched_at
    assert second.home_team.all_players[0].pts == 8


@pytest.mark.asyncio
async def test_live_callback_uses_source_players_before_final(monkeypatch):
    adapter = NBAApiAdapter(live_source_mode="cdn_primary")
    adapter.cache = CacheService()
    adapter._fetch_nba_web_box_score = AsyncMock(return_value=box("live", players=True))
    adapter._fetch_traditional_box_score = AsyncMock()
    monkeypatch.setattr(scoreboard, "stats_provider", adapter)
    callback = MagicMock()
    callback.answer = AsyncMock()
    callback.message.photo = None
    callback.message.edit_text = AsyncMock()

    await scoreboard.callback_scoreboard_box_score(
        callback, BoxScoreNavCallback(game_id=GAME_ID, team_side="home", page=1)
    )
    callback.answer.assert_awaited_once_with()
    text = callback.message.edit_text.call_args.kwargs["text"]
    assert "R.Player" in text
    assert "8" in text
    adapter._fetch_traditional_box_score.assert_not_awaited()


@pytest.mark.asyncio
async def test_callback_revalidates_scheduled_box_when_scoreboard_is_live(monkeypatch):
    adapter = NBAApiAdapter(live_source_mode="cdn_primary")
    adapter.cache = CacheService()
    await adapter.cache.set(f"stats:game:{GAME_ID}:boxscore", box("scheduled"), ttl=30)
    live_board = ScoreboardDTO(
        date_str="2026-10-06", total_games=1,
        games=[GameScoreEntryDTO(
            game_id=GAME_ID, home_team_id=1, home_team_name="Home", home_team_tri="HOM",
            away_team_id=2, away_team_name="Away", away_team_tri="AWY",
            status=GameStatus.LIVE,
        )],
    )
    await adapter.cache.set("stats:scoreboard:2026-10-06", live_board, ttl=30)
    adapter._fetch_nba_web_box_score = AsyncMock(return_value=box("live", players=True))
    adapter._fetch_traditional_box_score = AsyncMock()
    monkeypatch.setattr(scoreboard, "stats_provider", adapter)
    callback = MagicMock()
    callback.answer = AsyncMock()
    callback.message.photo = None
    callback.message.edit_text = AsyncMock()

    await scoreboard.callback_scoreboard_box_score(
        callback, BoxScoreNavCallback(game_id=GAME_ID, team_side="home", page=1)
    )
    assert "R.Player" in callback.message.edit_text.call_args.kwargs["text"]
    adapter._fetch_nba_web_box_score.assert_awaited_once_with(GAME_ID)
