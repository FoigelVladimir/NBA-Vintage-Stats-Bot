"""Unit tests for Start-Time Aware dynamic scoreboard TTL and cache invalidation on refresh."""
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch
import pytest

from bot.handlers.scoreboard import (
    callback_scoreboard_nav,
    set_scoreboard_stats_provider,
)
from bot.keyboards.scoreboard import ScoreboardNavCallback
from bot.schemas.scoreboard import GameScoreEntryDTO, GameStatus, ScoreboardDTO
from bot.services.cache_service import CacheService, calculate_scoreboard_ttl


def _create_scheduled_game(
    game_id: str = "0012600001",
    date_str: str = "2026-10-04",
    start_time_utc: datetime = None,
    start_time_msk: str = "02:00 МСК",
    status: GameStatus = GameStatus.SCHEDULED,
) -> GameScoreEntryDTO:
    if start_time_utc is None:
        # 02:00 MSK (UTC+3) is 23:00 UTC of previous day
        start_time_utc = datetime(2026, 10, 3, 23, 0, tzinfo=timezone.utc)
    return GameScoreEntryDTO(
        game_id=game_id,
        home_team_id=1610612748,
        home_team_name="Miami Heat",
        home_team_tri="MIA",
        away_team_id=1610612761,
        away_team_name="Toronto Raptors",
        away_team_tri="TOR",
        status=status,
        start_time_utc=start_time_utc,
        start_time_msk=start_time_msk,
    )


def test_scoreboard_ttl_before_start_time_is_15_minutes():
    """Verify that when current time is 01:50 MSK (before 02:00 MSK tip-off), TTL is 900 seconds."""
    game = _create_scheduled_game()
    sb = ScoreboardDTO(date_str="2026-10-04", games=[game])

    # 01:50 MSK is 22:50 UTC
    now_before = datetime(2026, 10, 3, 22, 50, tzinfo=timezone.utc)
    ttl = calculate_scoreboard_ttl(sb, now=now_before)
    assert ttl == 900


def test_scoreboard_ttl_after_start_time_drops_to_30_seconds():
    """Verify that when game tipoff has occurred (e.g. 02:05 MSK), TTL drops to <= 30 seconds even if status is still SCHEDULED."""
    game = _create_scheduled_game()
    sb = ScoreboardDTO(date_str="2026-10-04", games=[game])

    # 02:05 MSK is 23:05 UTC
    now_after = datetime(2026, 10, 3, 23, 5, tzinfo=timezone.utc)
    ttl = calculate_scoreboard_ttl(sb, now=now_after)
    assert ttl <= 30
    assert ttl == 30


def test_scoreboard_ttl_with_live_games():
    """Verify that active live games receive ultra-short 45 seconds TTL."""
    game = _create_scheduled_game(status=GameStatus.LIVE)
    sb = ScoreboardDTO(date_str="2026-10-04", games=[game])
    assert calculate_scoreboard_ttl(sb) == 45


def test_scoreboard_ttl_with_all_final_games():
    """Verify that completed days receive long 43200 seconds (12 hours) TTL."""
    game = _create_scheduled_game(status=GameStatus.FINAL)
    sb = ScoreboardDTO(date_str="2026-10-04", games=[game])
    assert calculate_scoreboard_ttl(sb) == 43200


@pytest.mark.asyncio
async def test_cache_service_invalidate_evicts_key():
    """Verify that CacheService.invalidate removes entry from in-memory cache."""
    cache = CacheService()
    await cache.set("stats:scoreboard:2026-10-04", "sample_payload", ttl=900)
    assert await cache.get("stats:scoreboard:2026-10-04") == "sample_payload"

    await cache.invalidate("stats:scoreboard:2026-10-04")
    assert await cache.get("stats:scoreboard:2026-10-04") is None


@pytest.mark.asyncio
async def test_refresh_button_invalidates_cache_and_refetches_when_game_started():
    """Verify that clicking [ 🔄 Обновить ] after game start time invalidates cached date and queries fresh scoreboard."""
    game_scheduled = _create_scheduled_game()
    sb_cached = ScoreboardDTO(date_str="2026-10-04", games=[game_scheduled])

    game_live = _create_scheduled_game(status=GameStatus.LIVE)
    sb_fresh = ScoreboardDTO(date_str="2026-10-04", games=[game_live])

    mock_cache = CacheService()
    await mock_cache.set("stats:scoreboard:2026-10-04", sb_cached, ttl=900)

    mock_provider = AsyncMock()
    mock_provider.cache = mock_cache
    mock_provider.get_scoreboard.return_value = sb_fresh
    mock_provider.invalidate_scoreboard_cache = AsyncMock()
    set_scoreboard_stats_provider(mock_provider)

    callback = AsyncMock()
    callback.message = AsyncMock()
    callback.message.photo = None

    # Simulate now being 02:05 MSK (past 02:00 MSK tip-off)
    now_past_start = datetime(2026, 10, 3, 23, 5, tzinfo=timezone.utc)
    with patch("bot.handlers.scoreboard.datetime") as mock_dt:
        mock_dt.now.return_value = now_past_start
        mock_dt.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)

        cb_data = ScoreboardNavCallback(action="refresh", date_str="2026-10-04")
        await callback_scoreboard_nav(callback, cb_data)

    # Invalidation must be called
    mock_provider.invalidate_scoreboard_cache.assert_called_once_with("2026-10-04")
    mock_provider.get_scoreboard.assert_called_once_with("2026-10-04")
    assert callback.message.edit_text.called
    callback.answer.assert_called_with("Запрошено обновление; показан доступный срез.", show_alert=False)
