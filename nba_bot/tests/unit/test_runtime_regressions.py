"""Regression checks for the production provider contract and daemon lifecycle."""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from bot.schemas.scoreboard import (
    BoxScorePlayerItemDTO, GameBoxScoreDTO, GameScoreEntryDTO, GameStatus,
    ScoreboardDTO, TeamBoxScoreDTO,
)
from bot.services.live_daemon import LiveDaemon, LiveFSMState
from bot.services.nba_api_adapter import NBAApiAdapter


@pytest.mark.asyncio
async def test_startup_seeding_preserves_existing_archive_values(test_session):
    from bot.database.repositories.archive import ArchiveRepository
    repo = ArchiveRepository(test_session)
    values = {"season_id": "1995-96", "decade": "1990s", "champion_name": "User reviewed champion",
              "runner_up_name": "User reviewed finalist", "finals_score": "4-2"}
    await repo.bulk_upsert([values])
    await repo.bulk_upsert([dict(values, champion_name="Default seed")], preserve_existing=True)
    test_session.expire_all()
    assert (await repo.get_season("1995-96")).champion_name == "User reviewed champion"


def test_database_standings_ignore_removed_catalog(monkeypatch):
    from bot.analytics.rules import standings_history

    class ForbiddenCatalog(dict):
        def get(self, *args, **kwargs):
            raise AssertionError("Removed catalog must never be read")
    monkeypatch.setattr(standings_history, "CURATED_HISTORICAL_STANDINGS", ForbiddenCatalog(), raising=False)
    snapshot = standings_history.get_historical_standings("2016-17")
    warriors = next(team for team in snapshot.west if team.abbreviation == "GSW")
    lakers = next(team for team in snapshot.west if team.abbreviation == "LAL")
    assert (warriors.wins, warriors.losses) == (67, 15)
    assert (lakers.wins, lakers.losses) == (26, 56)


def game(status=GameStatus.SCHEDULED, **overrides):
    return GameScoreEntryDTO(
        game_id=overrides.pop("game_id", "0022600001"), home_team_id=1,
        home_team_name="Home", home_team_tri="HOM", away_team_id=2,
        away_team_name="Away", away_team_tri="AWY", status=status, **overrides,
    )


def test_daemon_only_enters_pregame_within_three_minutes():
    daemon = LiveDaemon()
    far = game(start_time_utc=datetime.now(timezone.utc) + timedelta(hours=4))
    near = game(start_time_utc=datetime.now(timezone.utc) + timedelta(minutes=2))
    assert daemon.compute_next_state(ScoreboardDTO(date_str="2026-10-05", games=[far])) == LiveFSMState.IDLE
    assert daemon.compute_next_state(ScoreboardDTO(date_str="2026-10-05", games=[near])) == LiveFSMState.PRE_GAME


@pytest.mark.asyncio
async def test_final_burst_happens_once_per_game_day(monkeypatch):
    provider = NBAApiAdapter()
    scoreboard = ScoreboardDTO(date_str="2026-10-05", games=[game(GameStatus.FINAL, game_id="0012600001")])
    monkeypatch.setattr(provider, "get_scoreboard", AsyncMock(return_value=scoreboard))
    daemon = LiveDaemon(provider)
    await daemon.poll_once()
    assert daemon.state == LiveFSMState.FINAL_BURST
    await daemon.poll_once()
    assert daemon.state == LiveFSMState.IDLE
    provider.get_scoreboard.return_value = scoreboard.model_copy(update={"date_str": "2026-10-06"})
    await daemon.poll_once()
    assert daemon.state == LiveFSMState.FINAL_BURST


@pytest.mark.parametrize("now, expected", [
    (datetime(2026, 10, 5, 4, 29, tzinfo=timezone.utc), 60),
    (datetime(2026, 10, 5, 4, 30, tzinfo=timezone.utc), 86400),
    (datetime(2026, 10, 5, 20, 30, tzinfo=timezone.utc), 28800),
])
def test_nightly_schedule_uses_moscow_time_and_next_date(now, expected):
    assert LiveDaemon.seconds_until_nightly_audit(now) == expected


@pytest.mark.asyncio
async def test_postgame_uses_real_provider_methods_and_evicts_stale_slices(monkeypatch):
    provider = NBAApiAdapter()
    player = BoxScorePlayerItemDTO(player_id=42, player_name="Player", minutes="20:00")
    box = GameBoxScoreDTO(
        game_id="0022600001", game_date="2026-10-05", status="final",
        home_team=TeamBoxScoreDTO(game_id="0022600001", team_id=1, team_name="Home",
                                 team_tri="HOM", is_home=True, total_score=10, starters=[player]),
        away_team=TeamBoxScoreDTO(game_id="0022600001", team_id=2, team_name="Away",
                                 team_tri="AWY", is_home=False, total_score=5),
    )
    monkeypatch.setattr(provider, "get_game_box_score", AsyncMock(return_value=box))
    monkeypatch.setattr(provider, "get_career_stats", AsyncMock())
    monkeypatch.setattr(provider, "refresh_league_team_ratings", AsyncMock())
    monkeypatch.setattr("bot.services.live_daemon.asyncio.sleep", AsyncMock())
    await provider.cache.set("stats:42:career_raw", {"stale": True})
    await provider.cache.set("stats:42:current_season", {"stale": True})
    await provider.cache.set("stats:420:career", {"other": True})
    assert await LiveDaemon(provider).post_game_sync("0022600001") == 1
    provider.get_game_box_score.assert_awaited_once_with("0022600001")
    provider.get_career_stats.assert_awaited_once_with(42)
    assert await provider.cache.get("stats:42:career_raw") is None
    assert await provider.cache.get("stats:42:current_season") is None
    assert await provider.cache.get("stats:420:career") == {"other": True}


@pytest.mark.asyncio
async def test_incomplete_sync_is_retried_without_duplicate_inflight_jobs(monkeypatch):
    provider = NBAApiAdapter()
    monkeypatch.setattr(provider, "get_scoreboard", AsyncMock(return_value=ScoreboardDTO(
        date_str="2026-10-05", games=[game(GameStatus.FINAL)],
    )))
    daemon = LiveDaemon(provider)
    monkeypatch.setattr(daemon, "post_game_sync", AsyncMock(side_effect=[0, 1]))
    await daemon.poll_once()
    await asyncio.gather(*daemon._sync_tasks.values())
    assert "0022600001" not in daemon._synced_games
    await daemon.poll_once()
    await asyncio.gather(*daemon._sync_tasks.values())
    assert "0022600001" in daemon._synced_games
    await daemon.poll_once()
    assert daemon.post_game_sync.await_count == 2


@pytest.mark.asyncio
async def test_shutdown_waits_for_polling_nightly_and_postgame_tasks(monkeypatch):
    daemon = LiveDaemon()
    waiting = asyncio.Event()
    monkeypatch.setattr(daemon, "poll_once", AsyncMock(side_effect=waiting.wait))
    daemon.start()
    daemon._sync_tasks["game"] = asyncio.create_task(waiting.wait())
    tasks = [daemon._task, daemon._nightly_task, *daemon._sync_tasks.values()]
    await asyncio.sleep(0)
    await daemon.shutdown()
    assert all(task.done() for task in tasks)
    assert not daemon.is_running
    assert not daemon._sync_tasks


@pytest.mark.asyncio
async def test_force_ratings_refresh_bypasses_cache_and_sqlite(monkeypatch):
    provider = NBAApiAdapter()
    await provider.cache.set("stats:league_team_ratings:2026-27", [{"stale": True}])
    fetch = AsyncMock(return_value=[])
    monkeypatch.setattr(provider, "_fetch_and_persist_team_ratings", fetch)
    assert await provider.refresh_league_team_ratings() == []
    fetch.assert_awaited_once_with("2026-27")


def test_ui_and_daemon_share_the_same_provider(monkeypatch):
    import main
    from bot.services.player_search import PlayerSearchService
    monkeypatch.setattr(main.live_daemon, "stats_provider", main.live_daemon.stats_provider)
    monkeypatch.setattr(main.dp, "workflow_data", dict(main.dp.workflow_data))
    provider = NBAApiAdapter()
    monkeypatch.setattr(main.live_daemon, "sync_scheduler", main.live_daemon.sync_scheduler)
    worker = main.configure_stats_provider(provider, PlayerSearchService())
    from bot.services.local_stats_provider import LocalStatsProvider
    local = main.live_daemon.stats_provider
    assert isinstance(local, LocalStatsProvider)
    assert main.dp["services"].stats is local
    assert main.dp["services"].analytics.stats_provider is local
    assert main.live_daemon.sync_scheduler.local is local
    assert "get_game_box_score" in worker.handlers


@pytest.mark.asyncio
async def test_failed_startup_still_closes_background_and_database_resources(monkeypatch):
    import gc
    import main

    previous_gc = gc.get_threshold()
    monkeypatch.setattr(main.config, "gc_threshold0", 20000)

    async def failed_preload(search):
        assert gc.get_threshold() == (20000, previous_gc[1], previous_gc[2])
        raise RuntimeError("Preload failed")

    monkeypatch.setattr(main, "dp", MagicMock())
    monkeypatch.setattr(main, "on_startup", AsyncMock(side_effect=failed_preload))
    monkeypatch.setattr(main.live_daemon, "shutdown", AsyncMock())
    monkeypatch.setattr(main.db_writer, "stop", AsyncMock())
    close = AsyncMock()
    monkeypatch.setattr(main.bot.session, "close", close)
    monkeypatch.setattr(main, "engine", MagicMock(dispose=AsyncMock()))
    monkeypatch.setattr(main, "write_engine", MagicMock(dispose=AsyncMock()))
    with pytest.raises(RuntimeError, match="Preload failed"):
        await main.main()
    assert gc.get_threshold() == previous_gc
    main.live_daemon.shutdown.assert_awaited_once()
    main.db_writer.stop.assert_awaited_once()
    close.assert_awaited_once()
    main.engine.dispose.assert_awaited_once()
    main.write_engine.dispose.assert_awaited_once()


def test_database_url_normalization_preserves_memory_and_query_parameters(tmp_path):
    from sqlalchemy.engine import make_url
    from bot.config import BASE_DIR
    from bot.database.session import get_engine_url

    assert get_engine_url("sqlite+aiosqlite:///:memory:") == "sqlite+aiosqlite:///:memory:"
    relative = make_url(get_engine_url("sqlite+aiosqlite:///test.db?timeout=5"))
    assert relative.database == (BASE_DIR / "test.db").as_posix()
    assert relative.query["timeout"] == "5"
    absolute = "sqlite+aiosqlite:///" + (tmp_path / "test.db").as_posix()
    assert get_engine_url(absolute) == absolute


@pytest.mark.asyncio
async def test_middleware_finishes_reads_without_an_unqueued_commit():
    from sqlalchemy.ext.asyncio import AsyncSession
    from bot.middlewares.db import DatabaseSessionMiddleware

    session = AsyncMock(spec=AsyncSession)

    @asynccontextmanager
    async def factory():
        yield session

    handler = AsyncMock(return_value="ok")
    assert await DatabaseSessionMiddleware(factory)(handler, object(), {}) == "ok"
    session.commit.assert_not_awaited()
    session.rollback.assert_awaited_once()
