"""Unit tests for High-Load 5K scaling hardening: SQLite WAL, Throttling middleware, Zero-payload CDN previews, and Autonomous DB schemas."""
import time
from unittest.mock import AsyncMock, MagicMock
import pytest

from aiogram.types import CallbackQuery, Message, User

from bot.database.base import Base
from bot.database.models import HistoricalDraftPick, HistoricalStanding
from bot.database.session import configure_sqlite_pragmas
from bot.middlewares.throttling import ThrottlingMiddleware
from bot.presentation.media_preview import (
    build_player_headshot_url,
    build_team_logo_url,
    build_zero_payload_preview,
    get_link_preview_options,
)


def test_sqlite_wal_pragmas_configured():
    """Verify that SQLite connection applies high-concurrency WAL pragmas."""
    mock_cursor = MagicMock()
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cursor

    configure_sqlite_pragmas(mock_conn, None)

    executed_sql = [call.args[0] for call in mock_cursor.execute.call_args_list]
    assert "PRAGMA journal_mode=WAL;" in executed_sql
    assert "PRAGMA synchronous=NORMAL;" in executed_sql
    assert "PRAGMA busy_timeout=10000;" in executed_sql
    assert "PRAGMA cache_size=-64000;" in executed_sql
    assert "PRAGMA temp_store=MEMORY;" in executed_sql
    mock_cursor.close.assert_called_once()


@pytest.mark.asyncio
async def test_throttling_middleware_permits_normal_rate():
    """Under 3 clicks per second are allowed through without throttling."""
    middleware = ThrottlingMiddleware(max_clicks=3, window_seconds=1.0)
    handler = AsyncMock(return_value="OK")

    user = User(id=12345, is_bot=False, first_name="Test")
    event = MagicMock(spec=CallbackQuery)
    event.from_user = user
    event.answer = AsyncMock()

    data = {}

    for _ in range(3):
        res = await middleware(handler, event, data)
        assert res == "OK"

    assert handler.call_count == 3
    event.answer.assert_not_called()


@pytest.mark.asyncio
async def test_throttling_middleware_drops_fourth_click_with_toast():
    """4th click within 1.0s window is dropped and receives silent toast alert."""
    middleware = ThrottlingMiddleware(max_clicks=3, window_seconds=1.0)
    handler = AsyncMock(return_value="OK")

    user = User(id=12345, is_bot=False, first_name="Test")
    event = MagicMock(spec=CallbackQuery)
    event.from_user = user
    event.answer = AsyncMock()

    data = {}

    for _ in range(3):
        res = await middleware(handler, event, data)
        assert res == "OK"

    # 4th click
    res = await middleware(handler, event, data)
    assert res is None
    assert handler.call_count == 3
    event.answer.assert_called_once_with("⏳ Не так быстро!", show_alert=False)


@pytest.mark.asyncio
async def test_throttling_middleware_isolates_users():
    """Rate limit on User A does not affect User B."""
    middleware = ThrottlingMiddleware(max_clicks=3, window_seconds=1.0)
    handler = AsyncMock(return_value="OK")

    user_a = User(id=111, is_bot=False, first_name="UserA")
    event_a = MagicMock(spec=CallbackQuery)
    event_a.from_user = user_a
    event_a.answer = AsyncMock()

    user_b = User(id=222, is_bot=False, first_name="UserB")
    event_b = MagicMock(spec=CallbackQuery)
    event_b.from_user = user_b
    event_b.answer = AsyncMock()

    data = {}

    for _ in range(3):
        await middleware(handler, event_a, data)
    # User A 4th click throttled
    await middleware(handler, event_a, data)
    assert event_a.answer.call_count == 1

    # User B first click should pass cleanly
    res_b = await middleware(handler, event_b, data)
    assert res_b == "OK"
    event_b.answer.assert_not_called()


@pytest.mark.asyncio
async def test_throttling_middleware_admits_normal_messages():
    """Messages use the same admission path and remain usable at normal rate."""
    middleware = ThrottlingMiddleware(max_clicks=3, window_seconds=1.0)
    handler = AsyncMock(return_value="MSG_OK")

    msg_event = MagicMock(spec=Message)
    msg_event.from_user = User(id=12345, is_bot=False, first_name="Test")
    res = await middleware(handler, msg_event, {})
    assert res == "MSG_OK"
    assert handler.call_count == 1


def test_build_zero_payload_preview_player_headshot():
    """Verify player headshot CDN URL and LinkPreviewOptions attributes."""
    player_id = 2544
    url = build_player_headshot_url(player_id)
    assert url == "https://cdn.nba.com/headshots/nba/latest/1040x760/2544.png"

    prefix, options = build_zero_payload_preview(player_id, is_player=True)
    assert f'<a href="{url}">' in prefix
    assert options.url == url
    assert options.prefer_large_media is True
    assert options.show_above_text is True
    assert options.is_disabled is False


def test_build_zero_payload_preview_team_logo():
    """Verify team logo CDN URL and LinkPreviewOptions attributes."""
    team_id = 1610612738
    url = build_team_logo_url(team_id)
    assert url == "https://cdn.nba.com/logos/nba/1610612738/primary/L/logo.png"

    prefix, options = build_zero_payload_preview(team_id, is_player=False)
    assert f'<a href="{url}">' in prefix
    assert options.url == url
    assert options.prefer_large_media is True
    assert options.show_above_text is True
    assert options.is_disabled is False


def test_historical_models_metadata_registration():
    """Verify that HistoricalDraftPick and HistoricalStanding tables and schemas exist."""
    assert "historical_draft_picks" in Base.metadata.tables
    assert "historical_standings" in Base.metadata.tables

    draft_table = Base.metadata.tables["historical_draft_picks"]
    assert "season" in draft_table.columns
    assert "overall_pick" in draft_table.columns
    assert "player_name" in draft_table.columns
    assert "team_tri" in draft_table.columns

    standings_table = Base.metadata.tables["historical_standings"]
    assert "season" in standings_table.columns
    assert "conference" in standings_table.columns
    assert "rank" in standings_table.columns
    assert "team_id" in standings_table.columns
    assert "win_pct" in standings_table.columns
