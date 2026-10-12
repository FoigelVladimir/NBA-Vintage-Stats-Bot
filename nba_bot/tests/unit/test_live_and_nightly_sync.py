"""Unit tests for adaptive Live Daemon, interest-driven queue, and Nightly Audit service."""
import asyncio
from datetime import datetime, timedelta, timezone
import time as time_module
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from aiogram.exceptions import TelegramBadRequest

from bot.handlers.scoreboard import format_scoreboard_view
from bot.presentation.grid_formatter import format_live_scoreboard_header
from bot.schemas.scoreboard import (
    BoxScorePlayerItemDTO,
    GameBoxScoreDTO,
    GameScoreEntryDTO,
    GameStatus,
    ScoreboardDTO,
    TeamBoxScoreDTO,
)
from bot.services.live_daemon import LiveDaemon, LiveFSMState, TOP_50_STARS


def _build_dummy_game(game_id: str, status: GameStatus) -> GameScoreEntryDTO:
    return GameScoreEntryDTO(
        game_id=game_id,
        home_team_id=1610612738,
        home_team_name="Boston Celtics",
        home_team_tri="BOS",
        home_score=105 if status != GameStatus.SCHEDULED else None,
        away_team_id=1610612752,
        away_team_name="New York Knicks",
        away_team_tri="NYK",
        away_score=102 if status != GameStatus.SCHEDULED else None,
        status=status,
    )


def test_fsm_idle_state_no_games():
    """Empty scoreboard or None must yield IDLE state."""
    daemon = LiveDaemon()
    assert daemon.compute_next_state(None) == LiveFSMState.IDLE

    empty_sb = ScoreboardDTO(date_str="2025-07-15", games=[])
    assert daemon.compute_next_state(empty_sb) == LiveFSMState.IDLE


def test_fsm_pre_game_state_upcoming_games():
    """Scoreboard with upcoming games must transition to PRE_GAME."""
    daemon = LiveDaemon()
    games = [_build_dummy_game("00224001", GameStatus.SCHEDULED).model_copy(
        update={"start_time_utc": datetime.now(timezone.utc) + timedelta(minutes=2)}
    )]
    sb = ScoreboardDTO(date_str="2025-10-22", games=games)
    assert daemon.compute_next_state(sb) == LiveFSMState.PRE_GAME


def test_unknown_tipoff_does_not_enable_frequent_polling():
    board = ScoreboardDTO(date_str="2026-10-12", games=[_build_dummy_game("0022600001", GameStatus.SCHEDULED)])
    assert LiveDaemon().compute_next_state(board) == LiveFSMState.IDLE


def test_fsm_live_action_state_when_game_live():
    """Scoreboard with at least one live game must transition to LIVE_ACTION."""
    daemon = LiveDaemon()
    games = [
        _build_dummy_game("00224001", GameStatus.SCHEDULED),
        _build_dummy_game("00224002", GameStatus.LIVE),
        _build_dummy_game("00224003", GameStatus.FINAL),
    ]
    sb = ScoreboardDTO(date_str="2025-10-22", games=games)
    assert daemon.compute_next_state(sb) == LiveFSMState.LIVE_ACTION


def test_fsm_final_burst_state_all_final():
    """Scoreboard where all games are final must transition to FINAL_BURST."""
    daemon = LiveDaemon()
    games = [
        _build_dummy_game("00224001", GameStatus.FINAL),
        _build_dummy_game("00224002", GameStatus.FINAL),
    ]
    sb = ScoreboardDTO(date_str="2025-10-22", games=games)
    assert daemon.compute_next_state(sb) == LiveFSMState.FINAL_BURST


def test_adaptive_poll_intervals():
    """Validate polling intervals for all FSM states."""
    daemon = LiveDaemon()
    assert daemon.get_poll_interval(LiveFSMState.LIVE_ACTION) == 30
    assert daemon.get_poll_interval(LiveFSMState.PRE_GAME) == 60
    assert daemon.get_poll_interval(LiveFSMState.FINAL_BURST) == 60
    assert daemon.get_poll_interval(LiveFSMState.IDLE) == 3600


def test_interest_driven_game_watching():
    """Verify marking game watched and expiration after 180s."""
    daemon = LiveDaemon()
    game_id = "0022400100"

    assert daemon.is_game_watched(game_id) is False
    daemon.mark_game_watched(game_id)
    assert daemon.is_game_watched(game_id) is True

    # Simulate 181 seconds passing
    daemon.active_watched_games[game_id] = time_module.time() - 185
    assert daemon.is_game_watched(game_id) is False


@pytest.mark.asyncio
async def test_poll_once_interest_driven_box_score_fetch():
    """Poll cycle fetches box score only for actively watched games."""
    provider = AsyncMock()
    game_watched = _build_dummy_game("00224001", GameStatus.LIVE)
    game_unwatched = _build_dummy_game("00224002", GameStatus.LIVE)
    provider.get_scoreboard.return_value = ScoreboardDTO(
        date_str="2025-10-22",
        games=[game_watched, game_unwatched],
    )
    provider.get_game_box_score = AsyncMock()

    daemon = LiveDaemon(stats_provider=provider)
    daemon.mark_game_watched("00224001")

    sb = await daemon.poll_once("2025-10-22")
    assert sb is not None
    assert daemon.state == LiveFSMState.LIVE_ACTION

    provider.get_game_box_score.assert_called_once_with("00224001")


@pytest.mark.asyncio
async def test_post_game_sync_filters_dnp_and_updates_players():
    """Post-game sync extracts active players, filters out DNP, and updates career."""
    provider = AsyncMock()

    active_p1 = BoxScorePlayerItemDTO(
        player_id=2544,
        player_name="LeBron James",
        minutes="32:15",
        pts=25,
        reb=8,
        ast=9,
        is_starter=True,
    )
    dnp_p2 = BoxScorePlayerItemDTO(
        player_id=999999,
        player_name="Injured Player",
        minutes="DNP",
        is_starter=False,
        is_dnp=True,
    )
    active_p3 = BoxScorePlayerItemDTO(
        player_id=1628369,
        player_name="Jayson Tatum",
        minutes="35:00",
        pts=30,
        reb=10,
        ast=5,
        is_starter=True,
    )

    home_box = TeamBoxScoreDTO(
        game_id="00224001",
        team_id=1610612738,
        team_name="Boston Celtics",
        team_tri="BOS",
        is_home=True,
        total_score=110,
        starters=[active_p3],
        bench=[],
    )
    away_box = TeamBoxScoreDTO(
        game_id="00224001",
        team_id=1610612747,
        team_name="Los Angeles Lakers",
        team_tri="LAL",
        is_home=False,
        total_score=105,
        starters=[active_p1],
        bench=[dnp_p2],
    )

    provider.get_game_box_score.return_value = GameBoxScoreDTO(
        game_id="00224001",
        game_date="2025-10-22",
        status="final",
        home_team=home_box,
        away_team=away_box,
    )
    provider.get_career_stats = AsyncMock()

    daemon = LiveDaemon(stats_provider=provider)

    with patch("asyncio.sleep", new_callable=AsyncMock):
        synced_count = await daemon.post_game_sync("00224001")

    assert synced_count == 2
    called_ids = [call.args[0] for call in provider.get_career_stats.call_args_list]
    assert 2544 in called_ids
    assert 1628369 in called_ids
    assert 999999 not in called_ids


@pytest.mark.asyncio
async def test_nightly_audit_triggers_standings_and_prewarming():
    """Nightly audit triggers standings update and pre-warms top 50 stars."""
    provider = AsyncMock()
    provider.get_standings = AsyncMock()
    provider.get_career_stats = AsyncMock()

    daemon = LiveDaemon(stats_provider=provider)

    with patch("asyncio.sleep", new_callable=AsyncMock):
        await daemon.nightly_audit()

    provider.get_standings.assert_called_once()
    assert provider.get_career_stats.call_count == len(TOP_50_STARS)


def test_format_live_scoreboard_header_formatting():
    """Monospace live header renders correct badge and MSK timestamp."""
    fixed_dt = datetime(2026, 10, 3, 15, 45, 12, tzinfo=timezone.utc)
    header = format_live_scoreboard_header(fixed_dt)
    assert "│ 🟢 LIVE │ Данные: 18:45:12 МСК │" in header


@pytest.mark.asyncio
async def test_scoreboard_refresh_toast_when_message_not_modified():
    """Refreshing an unchanged scoreboard triggers '⚡️ Счет актуален (изменений нет)' toast."""
    from bot.handlers.scoreboard import callback_scoreboard_nav, set_scoreboard_stats_provider
    from bot.keyboards.scoreboard import ScoreboardNavCallback

    callback = AsyncMock()
    callback.data = "sb:refresh:2025-10-22:0"
    callback.message = AsyncMock()
    callback.message.photo = None
    callback.message.edit_text.side_effect = TelegramBadRequest(
        method="editMessageText",
        message="Bad Request: message is not modified: specified new message content and reply markup are exactly the same as a current content and reply markup of the message"
    )

    provider = AsyncMock()
    provider.get_scoreboard.return_value = ScoreboardDTO(
        date_str="2025-10-22",
        games=[_build_dummy_game("00224001", GameStatus.FINAL)],
    )
    set_scoreboard_stats_provider(provider)

    cb_data = ScoreboardNavCallback(action="refresh", date_str="2025-10-22", page=0)
    await callback_scoreboard_nav(callback, cb_data)

    callback.answer.assert_called_with("Запрошено обновление; показан доступный срез.", show_alert=False)


@pytest.mark.asyncio
async def test_live_daemon_lifecycle_start_stop():
    """Both background loops are cancelled and awaited during shutdown."""
    daemon = LiveDaemon()
    assert daemon.is_running is False
    daemon.start()
    await asyncio.sleep(0)
    assert daemon.is_running is True
    await daemon.shutdown()
    assert daemon.is_running is False
    assert daemon._task.done()
    assert daemon._nightly_task.done()
