"""Failure isolation, negative career evidence and correction-safe season coverage."""
import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from test_durable_sync_storage import storage
from bot.database.models import DataSnapshot, Player, PlayerStatusEvidence, SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.domain.publication import observed_fields
from bot.schemas.scoreboard import BoxScorePlayerItemDTO, GameBoxScoreDTO, TeamBoxScoreDTO, ScoreboardDTO, GameScoreEntryDTO
from bot.schemas.stats import PlayerSeasonStatsDTO
from bot.schemas.sync import SnapshotInput
from bot.services.active_career_source import fetch_active_career, parse_career_totals
from bot.services.background_sync import BackgroundSyncWorker
from bot.services.cache_service import CacheService
from bot.services.coverage_schedule import DailyCoverageScheduler
from bot.services.local_stats_provider import LocalStatsProvider, current_season, request_key
from bot.services.nba_api_adapter import NBAApiAdapter
from bot.services.refresh_policy import POLICIES


def raw_career(rows=None):
    return {"resultSets": [{"name": "CareerTotalsRegularSeason",
        "headers": ["PLAYER_ID", "GP", "PTS", "REB", "AST", "FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA"],
        "rowSet": [[42, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]] if rows is None else rows}]}


def observation(operation, args, value, stamp=None):
    return SnapshotInput(data_key=request_key(operation, args), kind=operation,
        payload={"value": value}, source="test", source_family="nba", source_version="1",
        fetched_at=stamp or datetime.now(timezone.utc), coverage_status="complete",
        known_fields=observed_fields(value))


def box(gid, pts=10):
    player = BoxScorePlayerItemDTO(player_id=42, player_name="Rookie", minutes="10:00",
        pts=pts, reb=2, ast=1, fgm=pts // 2, fga=10, fg3m=0, fg3a=0, ftm=0, fta=0,
        tov=1, pf=1, oreb=1, dreb=1, plus_minus=0)
    return GameBoxScoreDTO(game_id=gid, game_date=f"{current_season()[:4]}-10-21", status="final",
        home_team=TeamBoxScoreDTO(game_id=gid, team_id=1, team_name="A", team_tri="AAA",
            is_home=True, total_score=pts, all_players=[player]),
        away_team=TeamBoxScoreDTO(game_id=gid, team_id=2, team_name="B", team_tri="BBB",
            is_home=False, total_score=0, all_players=[]))


def box_observation(gid, pts, stamp):
    value = observation("get_game_box_score", {"game_id": gid}, box(gid, pts).model_dump(mode="json"), stamp)
    return value.model_copy(update={"game_status": "final"})


def test_zero_career_is_confirmed_absence_not_shooting_zero_percent():
    value = parse_career_totals(raw_career(), 42)
    assert value.no_regular_season_games and value.gp_total == 0
    assert value.fg_pct is None and value.fg3_pct is None
    with pytest.raises(ValueError):
        parse_career_totals(raw_career([]), 42)
    with pytest.raises(ValueError):
        parse_career_totals(raw_career(), 43)


@pytest.mark.asyncio
@pytest.mark.parametrize("identity,flag,valid", [(42, "N", True), (43, "N", False), (42, "Y", False)])
async def test_empty_career_requires_official_identity_and_no_games(identity, flag, valid):
    transport = type("Transport", (), {"_proxy": None})()
    transport._execute_with_resilience = AsyncMock(side_effect=[raw_career([]), {"resultSets": [{
        "name": "CommonPlayerInfo", "headers": ["PERSON_ID", "GAMES_PLAYED_FLAG"], "rowSet": [[identity, flag]]}]}])
    if valid:
        assert (await fetch_active_career(transport, 42)).no_regular_season_games
    else:
        with pytest.raises(ValueError):
            await fetch_active_career(transport, 42)


@pytest.mark.asyncio
async def test_empty_career_never_erases_existing_regular_games(storage):
    stamp = datetime.now(timezone.utc)
    async with storage() as session:
        repo = SyncRepository(session)
        old = observation("get_career_stats", {"player_id": 42}, {"gp_total": 10}, stamp)
        await repo.publish(old)
        empty = observation("get_career_stats", {"player_id": 42}, {"gp_total": 0, "no_regular_season_games": True}, stamp + timedelta(seconds=1))
        assert (await repo.publish(empty))[1:] == (False, "career_games_regression")
        assert (await repo.latest(old.data_key)).payload["value"]["gp_total"] == 10


@pytest.mark.asyncio
@pytest.mark.parametrize("operation,seconds", [("get_scoreboard", 30), ("get_game_box_score", 60)])
async def test_manual_refreshes_share_one_job_and_obey_live_cadence(storage, operation, seconds):
    from bot.services.live_refresh_router import LiveRefreshRouter
    stamp = datetime.now(timezone.utc)
    args = {"game_date": "2026-10-21"} if operation == "get_scoreboard" else {"game_id": "0012600001"}
    async with storage() as session:
        repo = SyncRepository(session)
        await repo.publish(observation(operation, args, {}, stamp))
        router = LiveRefreshRouter()
        ids = [await router.enqueue(repo, operation, args, priority=100) for _ in range(3)]
        assert len(set(ids)) == 1
        job = await session.get(SyncJob, ids[0])
        assert job.next_attempt_at >= (stamp + timedelta(seconds=seconds)).replace(tzinfo=None)
        assert await repo.claim("early", at=stamp + timedelta(seconds=seconds - 1)) is None
        assert await repo.claim("due", at=stamp + timedelta(seconds=seconds + 1)) is not None


@pytest.mark.asyncio
async def test_weekly_career_policy_and_final_invalidation(storage):
    stamp = datetime.now(timezone.utc)
    async with storage() as session:
        session.add(Player(id=42, full_name="Rookie", first_name="R", last_name="R", is_active=True))
        await session.commit()
        await SyncRepository(session).publish(observation("get_career_stats", {"player_id": 42},
            {"gp_total": 0, "no_regular_season_games": True}, stamp - timedelta(days=2)))
        await SyncRepository(session).publish(observation("get_player_bio", {"player_id": 42}, {}, stamp))
    local = LocalStatsProvider(session_factory=storage)
    await DailyCoverageScheduler(local).tick(force=True)
    async with storage() as session:
        assert await session.scalar(select(SyncJob.id).where(SyncJob.operation == "get_career_stats")) is None
        await SyncRepository(session).publish(box_observation("0022600001", 10, stamp))
    await DailyCoverageScheduler(local).tick(force=True)
    async with storage() as session:
        assert await session.scalar(select(SyncJob.state).where(SyncJob.operation == "get_career_stats")) == "pending"


@pytest.mark.asyncio
async def test_official_certification_then_local_new_game_and_correction(storage):
    stamp = datetime(int(current_season()[:4]), 10, 22, 3, tzinfo=timezone.utc)
    async with storage() as session:
        session.add(Player(id=42, full_name="Rookie", first_name="R", last_name="R", is_active=True))
        await session.commit()
        repo = SyncRepository(session)
        day = f"{current_season()[:4]}-10-21"
        board = ScoreboardDTO(date_str=day, games=[GameScoreEntryDTO(game_id=gid, home_team_id=1,
            away_team_id=2, home_team_name="A", away_team_name="B", home_team_tri="AAA", away_team_tri="BBB",
            status="final") for gid in ("0022600001", "0022600002")])
        await repo.publish(observation("get_scoreboard", {"game_date": day}, board.model_dump(mode="json"), stamp))
        await repo.publish(box_observation("0022600001", 10, stamp))
        stats = PlayerSeasonStatsDTO(season=current_season(), gp=1, pts_per_game=10, reb_per_game=2,
            ast_per_game=1, fgm_per_game=5, fga_per_game=10, fg3m_per_game=0, fg3a_per_game=0,
            ftm_per_game=0, fta_per_game=0).model_dump(mode="json")
        batch = observation("get_active_player_stats", {"season": current_season()}, {"42": stats}, stamp + timedelta(seconds=1))
        await repo.publish(batch)
        key = request_key("get_current_season_stats", {"player_id": 42})
        assert (await repo.latest(key)).payload["coverage_game_ids"] == ["0022600001"]
        board_key = request_key("get_scoreboard", {"game_date": day})
        await session.execute(DataSnapshot.__table__.update().where(DataSnapshot.data_key == board_key).values(coverage_status="partial"))
        await session.commit()
        await repo.publish(box_observation("0022600002", 20, stamp + timedelta(seconds=2)))
        assert (await repo.latest(key)).payload["value"]["gp"] == 1
        await repo.publish(observation("get_scoreboard", {"game_date": day}, board.model_dump(mode="json"), stamp + timedelta(seconds=2)))
        await repo.publish(box_observation("0022600002", 20, stamp + timedelta(seconds=3)))
        saved = await repo.latest(key)
        assert saved.payload["value"]["gp"] == 2 and saved.payload["value"]["pts_per_game"] == 15
        await repo.publish(box_observation("0022600002", 18, stamp + timedelta(seconds=4)))
        assert (await repo.latest(key)).payload["value"]["pts_per_game"] == 14
        await repo.publish(box_observation("0012600003", 100, stamp + timedelta(seconds=5)))
        assert (await repo.latest(key)).payload["value"]["gp"] == 2


@pytest.mark.asyncio
async def test_uncovered_local_games_do_not_override_full_official_season(storage):
    stamp = datetime.now(timezone.utc)
    async with storage() as session:
        session.add(Player(id=42, full_name="R", first_name="R", last_name="R", is_active=True))
        await session.commit()
        repo = SyncRepository(session)
        stats = PlayerSeasonStatsDTO(season=current_season(), gp=50, pts_per_game=20).model_dump(mode="json")
        await repo.publish(observation("get_active_player_stats", {"season": current_season()}, {"42": stats}, stamp))
        await repo.publish(box_observation("0022600001", 10, stamp + timedelta(seconds=1)))
        saved = await repo.latest(request_key("get_current_season_stats", {"player_id": 42}))
        assert saved.payload["value"]["gp"] == 50 and "coverage_game_ids" not in saved.payload


@pytest.mark.asyncio
async def test_retention_preserves_status_review_and_current_hash(storage):
    stamp = datetime.now(timezone.utc) - timedelta(days=100)
    async with storage() as session:
        repo = SyncRepository(session)
        review = SnapshotInput(data_key="review:42", kind="player_status_review", payload={"reason": "conflict"},
            source="test", source_version="1", source_family="nba", fetched_at=stamp, verification_status="disputed")
        sid, _, _ = await repo.publish(review)
        row = await session.get(DataSnapshot, sid)
        session.add(PlayerStatusEvidence(player_id=42, status="active", effective_at="2026-10-01",
            source_url="https://www.nba.com/", source_sha256=row.content_sha256, fetched_at=stamp.isoformat()))
        await session.commit()
        await repo.cleanup()
        assert await session.get(DataSnapshot, sid) is not None


@pytest.mark.asyncio
async def test_cache_capacity_and_background_close():
    cache = CacheService(max_entries=2)
    await cache.set("a", 1)
    await cache.set("b", 2)
    assert await cache.get("a") == 1
    await cache.set("c", 3)
    assert await cache.get("b") is None
    await cache.set("stale", 0, ttl=-1)
    await cache.get_swr("stale", revalidate_coro_fn=lambda: asyncio.sleep(100))
    await cache.close()
    assert not cache._tasks and not cache._cache


def test_every_public_operation_has_a_policy_and_live_gates_are_independent():
    from bot.services.local_stats_provider import RESULT_TYPES
    assert set(POLICIES) == set(RESULT_TYPES)
    adapter = NBAApiAdapter()
    assert adapter._web_gate is not adapter._stats_gate


@pytest.mark.asyncio
async def test_low_priority_capacity_reserves_room_for_live(storage):
    async with storage() as session:
        repo = SyncRepository(session, max_pending_jobs=10)
        for number in range(9):
            await repo.enqueue(f"bio:{number}", "get_player_bio", {"player_id": number})
        with pytest.raises(ValueError, match="capacity"):
            await repo.enqueue("bio:10", "get_player_bio", {"player_id": 10})
        await repo.enqueue("live:1", "get_game_box_score", {"game_id": "0022600001"}, priority=90)
        assert (await repo.claim("live", operations=frozenset({"get_game_box_score"}))).priority == 90


@pytest.mark.asyncio
async def test_final_ledger_keeps_a_player_without_active_catalog_entry(storage):
    from bot.database.models import LivePlayerGame
    async with storage() as session:
        await SyncRepository(session).publish(box_observation("0022600001", 10, datetime.now(timezone.utc)))
        assert (await session.get(LivePlayerGame, ("0022600001", 42))).statistics["pts"] == 10


def test_schema_versions_are_idempotent_and_reject_future_versions():
    from sqlalchemy import create_engine
    from bot.database.base import Base
    from bot.database.schema_migrations import migrate_versioned
    engine = create_engine("sqlite:///:memory:")
    try:
        with engine.begin() as connection:
            Base.metadata.create_all(connection)
            migrate_versioned(connection)
            migrate_versioned(connection)
            assert list(connection.exec_driver_sql("SELECT version FROM schema_version ORDER BY version").scalars()) == [1, 2, 3]
            assert not list(connection.exec_driver_sql("PRAGMA foreign_key_check"))
            connection.exec_driver_sql("INSERT INTO schema_version VALUES (4, 'future', '2026-10-11')")
            with pytest.raises(ValueError, match="newer"):
                migrate_versioned(connection)
    finally:
        engine.dispose()


@pytest.mark.asyncio
async def test_physical_request_budget_survives_worker_recreation(storage):
    from bot.services.request_budget import refresh_budget
    calls = 0
    async def failing(args):
        nonlocal calls
        for _ in range(2):
            refresh_budget.get().consume()
            calls += 1
        raise ValueError("partial response")
    key = request_key("get_player_bio", {"player_id": 42})
    async with storage() as session:
        await SyncRepository(session).enqueue(key, "get_player_bio", {"player_id": 42})
    for _ in range(2):
        worker = BackgroundSyncWorker({"get_player_bio": failing}, session_factory=storage)
        assert await worker.run_once()
        async with storage() as session:
            job = await session.scalar(select(SyncJob).where(SyncJob.data_key == key))
            job.next_attempt_at = datetime.now(timezone.utc).replace(tzinfo=None)
            await session.commit()
    assert calls == 3 and job.network_attempts == 3 and job.state == "failed"


@pytest.mark.asyncio
async def test_unverified_roster_identity_cannot_leak_into_official_players_seasons(storage, monkeypatch):
    from bot.database.models import TeamSeasonAppearance
    from bot.database.repositories.season_roster import SeasonRosterRepository
    monkeypatch.setattr(SeasonRosterRepository, "_source_ids", AsyncMock(return_value={100: -42}))
    async with storage() as session:
        for tid in (1, 2):
            session.add(TeamSeasonAppearance(season="1950-51", season_type="Regular Season", team_id=tid,
                team_name=f"Archive {tid}", team_tri=f"T{tid}", player_id=100, player_name="Shared name",
                games_played=10, points=50, source="bref_v56", source_version="historical_identity_v1",
                fetched_at=datetime.now(timezone.utc), coverage_status="partial"))
        await session.commit()
        repo = SeasonRosterRepository(session)
        assert await repo.get_player_season_appearances(100) == []
        assert (await repo.get_appearances(1, "1950-51"))[0].player_id == -42
        assert len(await repo.get_player_teams(-42, "1950-51")) == 2
        assert await repo.get_multi_team_player_ids([-42, 100], "1950-51") == {-42}
        assert await repo.get_season_clubs([-42], "1950-51") == {-42: ["Archive 1", "Archive 2"]}


@pytest.mark.asyncio
async def test_first_regular_participation_reopens_confirmed_zero_career(storage):
    async with storage() as session:
        session.add(Player(id=42, full_name="Rookie", first_name="R", last_name="R", is_active=False))
        session.add(PlayerStatusEvidence(player_id=42, status="never_played_nba", effective_at="2026-07-01",
            source_url="https://stats.nba.com/stats/commonplayerinfo", source_sha256="a" * 64,
            fetched_at="2026-07-01T00:00:00+00:00"))
        await session.commit()
        repo = SyncRepository(session)
        await repo.publish(box_observation("0012600001", 10, datetime.now(timezone.utc)))
        assert (await session.get(PlayerStatusEvidence, 42)).status == "never_played_nba"
        sid, accepted, _ = await repo.publish(box_observation("0022600001", 10, datetime.now(timezone.utc)))
        assert accepted and (await session.get(PlayerStatusEvidence, 42)).status == "active"
        assert (await session.get(Player, 42)).is_active
        assert (await session.get(PlayerStatusEvidence, 42)).source_sha256 == (await session.get(DataSnapshot, sid)).content_sha256
    await DailyCoverageScheduler(LocalStatsProvider(session_factory=storage)).tick(force=True)
    async with storage() as session:
        assert await session.scalar(select(SyncJob).where(SyncJob.operation == "get_career_stats"))


@pytest.mark.asyncio
async def test_failed_half_open_probe_does_not_repeat_the_http_call():
    import requests
    import time
    from bot.services.nba_api_adapter import CircuitState
    from bot.services.base_stats_provider import StatsServiceUnavailableError
    adapter = NBAApiAdapter()
    adapter._min_request_interval = 0
    adapter.circuit_breaker.state = CircuitState.OPEN
    adapter.circuit_breaker.last_failure_time = time.time() - 121
    calls = 0
    def failing():
        nonlocal calls
        calls += 1
        raise requests.Timeout()
    try:
        with pytest.raises(StatsServiceUnavailableError):
            await adapter._execute_with_resilience(failing)
        assert calls == 1 and adapter.circuit_breaker.state == CircuitState.OPEN
    finally:
        await adapter.close()


@pytest.mark.asyncio
async def test_unconfirmed_absence_waits_week_but_regular_participation_unblocks(storage):
    from bot.services.active_career_source import CareerAbsenceUnconfirmedError
    from bot.services.request_budget import refresh_budget
    calls = 0
    async def ambiguous(args):
        nonlocal calls
        refresh_budget.get().consume()
        refresh_budget.get().consume()
        calls += 1
        raise CareerAbsenceUnconfirmedError()
    async with storage() as session:
        session.add(Player(id=42, full_name="Rookie", first_name="R", last_name="R", is_active=True))
        await session.commit()
        await SyncRepository(session).enqueue(request_key("get_career_stats", {"player_id": 42}),
            "get_career_stats", {"player_id": 42})
    worker = BackgroundSyncWorker({"get_career_stats": ambiguous}, session_factory=storage)
    assert await worker.run_once()
    async with storage() as session:
        job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_career_stats"))
        assert job.state == "failed" and job.last_error == "career_absence_unconfirmed"
        assert job.next_attempt_at > datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=6)
        retry = job.next_attempt_at
        await SyncRepository(session).publish(box_observation("0012600001", 10, datetime.now(timezone.utc)))
        await session.refresh(job)
        assert job.next_attempt_at == retry
    await DailyCoverageScheduler(LocalStatsProvider(session_factory=storage)).tick(force=True)
    async with storage() as session:
        job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_career_stats"))
        assert job.state == "failed"
        await SyncRepository(session).publish(box_observation("0022600001", 10, datetime.now(timezone.utc)))
    await DailyCoverageScheduler(LocalStatsProvider(session_factory=storage)).tick(force=True)
    async with storage() as session:
        job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_career_stats"))
        assert job.state == "pending" and job.network_attempts == 0
    assert calls == 1


@pytest.mark.asyncio
async def test_monitor_heartbeat_continues_during_slow_backup(tmp_path, monkeypatch):
    import json
    import os
    from types import SimpleNamespace
    from bot.config import config
    from bot.services.operational_monitor import OperationalMonitor
    from bot.services import operational_monitor, pilot_metrics
    from bot.database import session as db_session
    from scripts import backup_primary
    (tmp_path / "data").mkdir()
    database = tmp_path / "primary.sqlite"
    database.touch()
    monkeypatch.setattr(config, "backup_directory", str(tmp_path / "backups"))
    monkeypatch.setattr("bot.config.BASE_DIR", tmp_path)
    monkeypatch.setattr(db_session, "get_database_file_path", lambda: database)
    monkeypatch.setattr(pilot_metrics, "flush", AsyncMock())
    health_calls = []
    def health(path):
        health_calls.append(path)
        return {"free_bytes": 100 * 1024**3}
    def slow_backup(*args, **kwargs):
        assert kwargs['stop_event'].wait(5), "shutdown must stop the backup thread"
        return {"backup": "fake.sqlite"}
    monkeypatch.setattr(operational_monitor, "storage_health", health)
    monkeypatch.setattr(backup_primary, "backup", slow_backup)
    monkeypatch.setattr(backup_primary, "verify_restore", lambda *a, **k: {"integrity": "ok"})
    monitor = OperationalMonitor(SimpleNamespace(_running=True), interval=.01)
    monitor.start()
    try:
        for _ in range(100):
            if len(health_calls) >= 2:
                break
            await asyncio.sleep(.01)
        saved = json.loads((tmp_path / "data" / "runtime-health.json").read_text())
        assert saved['pid'] == os.getpid() and len(health_calls) >= 2
        assert monitor.backup_task is not None and not monitor.backup_task.done()
    finally:
        await monitor.shutdown()
    assert monitor.backup_task.done()


@pytest.mark.asyncio
async def test_fifteen_live_games_finish_while_stats_lane_is_blocked(storage):
    import time
    adapter = NBAApiAdapter()
    entered, release = asyncio.Event(), asyncio.Event()
    blocked_sources = 0
    async def slow_stats(args):
        nonlocal blocked_sources
        blocked_sources += 1
        if blocked_sources == 2:
            entered.set()
        await release.wait()
        return observation("get_player_bio", args, {})
    async def live(args):
        async with adapter._web_gate.acquire(2):
            await asyncio.sleep(2)
        value = box(args["game_id"]).model_copy(update={"status": "live"})
        saved = observation("get_game_box_score", args, value.model_dump(mode="json"))
        return saved.model_copy(update={"game_status": "live"})
    async with storage() as session:
        repo = SyncRepository(session)
        await repo.enqueue(request_key("get_player_bio", {"player_id": 42}), "get_player_bio", {"player_id": 42})
        await repo.enqueue(request_key("get_scoreboard", {"game_date": "2026-10-21"}),
            "get_scoreboard", {"game_date": "2026-10-21"}, priority=100)
        for number in range(15):
            args = {"game_id": f"00226{number:05d}"}
            await repo.enqueue(request_key("get_game_box_score", args), "get_game_box_score", args, priority=90)
    from bot.services.application_services import build_application_services
    from bot.services.live_daemon import LiveDaemon
    worker = build_application_services(adapter, LiveDaemon(), storage).worker
    worker.handlers = {"get_player_bio": slow_stats, "get_scoreboard": slow_stats, "get_game_box_score": live}
    blocked = asyncio.gather(worker.run_once("0"), worker.run_once("2"))
    try:
        await entered.wait()
        started = time.monotonic()
        for _ in range(15):
            assert await worker.run_once("1")
        assert time.monotonic() - started < 60
        assert not blocked.done()
        async with storage() as session:
            completed = list(await session.scalars(select(SyncJob).where(SyncJob.operation == "get_game_box_score")))
            assert len(completed) == 15 and all(job.state == "completed" for job in completed)
    finally:
        release.set()
        await blocked
        await adapter.close()
