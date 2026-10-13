"""Restart-safe polling limits on SQLite, with all HTTP replaced at the boundary."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

import pytest
from bot.database.models import SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.schemas.operations import request_key
from bot.schemas.scoreboard import GameScoreEntryDTO, ScoreboardDTO
from bot.schemas.sync import SnapshotInput
from bot.services.background_sync import BackgroundSyncWorker
from bot.services.durable_live_scheduler import DurableLiveScheduler
from bot.services.live_daemon import LiveDaemon
from bot.services.local_stats_provider import LocalStatsProvider
from bot.services.source_policy import SourceBackpressure
from sqlalchemy import select
from test_local_stats_provider import maker as maker
from test_local_sync_pipeline import box


@pytest.fixture
def clock(monkeypatch):
    moments = [
        datetime.now(timezone.utc).replace(hour=16, minute=0, second=0, microsecond=0)
    ]

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return moments[0].astimezone(tz) if tz else moments[0].replace(tzinfo=None)

    for name in (
        "durable_live_scheduler",
        "live_daemon",
        "live_refresh_router",
        "live_request_window",
        "local_stats_provider",
        "background_sync",
    ):
        monkeypatch.setattr(f"bot.services.{name}.datetime", Clock)
    monkeypatch.setattr("bot.database.repositories.sync.now_utc", lambda: moments[0])
    return moments


async def publish_board(maker, now, phase, *, start=None, age=0):
    day = now.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    game = GameScoreEntryDTO(
        game_id="0012600001",
        home_team_id=1,
        home_team_name="Home",
        home_team_tri="AAA",
        away_team_id=2,
        away_team_name="Away",
        away_team_tri="BBB",
        status=phase,
        start_time_utc=start,
    )
    board = ScoreboardDTO(date_str=day, games=[game])
    async with maker() as session:
        repo = SyncRepository(session)
        previous = (
            now.astimezone(ZoneInfo("America/New_York")).date() - timedelta(days=1)
        ).isoformat()
        await repo.publish(
            SnapshotInput(
                data_key=request_key("get_scoreboard", {"game_date": previous}),
                kind="get_scoreboard",
                payload={"value": {"date_str": previous, "games": []}},
                source="fixture",
                source_family="test",
                source_version="1",
                fetched_at=now,
                fresh_until=now + timedelta(hours=1),
            )
        )
        await repo.publish(
            SnapshotInput(
                data_key=request_key("get_scoreboard", {"game_date": day}),
                kind="get_scoreboard",
                payload={"value": board.model_dump(mode="json")},
                source="fixture",
                source_family="test",
                source_version="1",
                fetched_at=now - timedelta(seconds=age),
                fresh_until=now,
            )
        )
    return day


def scheduler_for(maker):
    local = LocalStatsProvider(session_factory=maker)
    scheduler = DurableLiveScheduler(local, LiveDaemon(local))
    scheduler.coverage.tick = AsyncMock()
    scheduler.postgame.catch_up = AsyncMock()
    scheduler.schedule_daily_batch = AsyncMock()
    return scheduler


@pytest.mark.asyncio
@pytest.mark.parametrize("seconds", [None, 181, 180, 179, -60])
async def test_game_page_opens_only_in_three_minute_window(maker, clock, seconds):
    start = clock[0] + timedelta(seconds=seconds) if seconds is not None else None
    await publish_board(maker, clock[0], "scheduled", start=start)
    scheduler = scheduler_for(maker)
    await scheduler.tick()
    await scheduler.tick()
    async with maker() as session:
        jobs = list(
            await session.scalars(
                select(SyncJob).where(SyncJob.operation == "get_game_box_score")
            )
        )
    assert len(jobs) == int(seconds is not None and seconds <= 180)
    if seconds == 181:
        assert (
            scheduler.next_delay == 1
        )  # Wake at the window, rather than an hour later.


@pytest.mark.asyncio
@pytest.mark.parametrize("saved_box", [False, True])
async def test_closed_final_does_not_reopen_on_reads_restart_or_nightly(
    maker, clock, saved_box
):
    day = await publish_board(maker, clock[0], "final", age=600)
    if saved_box:
        value = box("final").model_copy(update={"game_date": day})
        async with maker() as session:
            await SyncRepository(session).publish(
                SnapshotInput(
                    data_key=request_key(
                        "get_game_box_score", {"game_id": value.game_id}
                    ),
                    kind="get_game_box_score",
                    payload={"value": value.model_dump(mode="json")},
                    source="fixture",
                    source_family="test",
                    source_version="1",
                    fetched_at=clock[0] - timedelta(minutes=10),
                    game_status="final", coverage_status="complete",
                )
            )
    for _ in range(2):
        scheduler = scheduler_for(maker)
        await scheduler.tick()
        await scheduler.nightly()
        await scheduler.local.get_scoreboard(day)  # The UI read also respects closure.
        scheduler.schedule_daily_batch.assert_awaited()
    async with maker() as session:
        jobs = list(
            await session.scalars(
                select(SyncJob).where(
                    SyncJob.operation.in_(("get_game_box_score", "get_scoreboard"))
                )
            )
        )
        repair = [job for job in jobs if "game_id" in job.arguments]
        assert len(repair) == int(not saved_box)
        if repair:
            assert repair[0].state == "pending"
            assert repair[0].next_attempt_at.replace(tzinfo=timezone.utc) >= clock[0]
        assert (
            await SyncRepository(session).latest("final-origin:0012600001") is not None
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "operation", ["get_game_box_score", "get_game_box_score_fallback", "get_scoreboard"]
)
async def test_delayed_jobs_stop_before_transport_after_final_deadline(
    maker, clock, operation
):
    day = await publish_board(maker, clock[0], "final")
    arguments = (
        {"game_date": day}
        if operation == "get_scoreboard"
        else {"game_id": "0012600001"}
    )
    async with maker() as session:
        await SyncRepository(session).enqueue(
            request_key(operation, arguments), operation, arguments
        )
    async with maker() as session:
        value = box("final").model_copy(update={"game_date": day})
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_game_box_score", {"game_id": value.game_id}),
            kind="get_game_box_score", payload={"value": value.model_dump(mode="json")},
            source="fixture", source_family="test", source_version="1",
            fetched_at=clock[0], game_status="final", coverage_status="complete"))
    await scheduler_for(maker).tick()
    clock[0] += timedelta(seconds=181)
    transport = AsyncMock()
    worker = BackgroundSyncWorker({operation: transport}, session_factory=maker)
    for _ in range(4):
        await worker.run_once()
    transport.assert_not_awaited()
    async with maker() as session:
        job = await session.scalar(
            select(SyncJob).where(SyncJob.operation == operation)
        )
        assert job.state == "failed" and job.last_error == "live_window_closed"
    await scheduler_for(maker).tick()
    await worker.run_once()
    transport.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("stale_live_protocol", [False, True])
async def test_worker_respects_final_board_before_scheduler_creates_marker(
    maker, clock, stale_live_protocol
):
    day = await publish_board(maker, clock[0], "final", age=600)
    args = {"game_id": "0012600001"}
    async with maker() as session:
        repo = SyncRepository(session)
        if stale_live_protocol:
            value = box().model_copy(update={"game_date": day})
            await repo.publish(
                SnapshotInput(
                    data_key=request_key("get_game_box_score", args),
                    kind="get_game_box_score",
                    payload={"value": value.model_dump(mode="json")},
                    source="fixture",
                    source_family="test",
                    source_version="1",
                    fetched_at=clock[0] - timedelta(minutes=20),
                    game_status="live",
                )
            )
        await repo.enqueue(
            request_key("get_game_box_score", args), "get_game_box_score", args
        )
    transport = AsyncMock()
    worker = BackgroundSyncWorker(
        {"get_game_box_score": transport}, session_factory=maker
    )
    assert await worker.run_once()
    transport.assert_awaited_once()
    async with maker() as session:
        assert await SyncRepository(session).latest("final-origin:0012600001") is None
        job = await session.scalar(
            select(SyncJob).where(SyncJob.operation == "get_game_box_score")
        )
        assert job.last_error != "live_window_closed"


@pytest.mark.asyncio
async def test_postgame_calendar_verification_survives_closed_live_window(maker, clock):
    day = await publish_board(maker, clock[0], "final", age=600)
    args = {"game_date": day}
    async with maker() as session:
        await SyncRepository(session).enqueue(
            request_key("get_scoreboard", args), "get_scoreboard", args, priority=20
        )

    async def verify(arguments):
        return SnapshotInput(
            data_key=request_key("get_scoreboard", arguments),
            kind="get_scoreboard",
            payload={"value": {"date_str": day, "games": []}},
            source="fixture",
            source_family="test",
            source_version="1",
            fetched_at=clock[0],
        )

    transport = AsyncMock(side_effect=verify)
    worker = BackgroundSyncWorker({"get_scoreboard": transport}, session_factory=maker)
    assert await worker.run_once()
    transport.assert_awaited_once_with(args)


@pytest.mark.asyncio
async def test_403_keeps_worker_alive_preserves_pause_and_other_jobs_progress(
    maker, clock
):
    day = await publish_board(maker, clock[0], "live")
    arguments = {"game_id": "0012600001"}
    async with maker() as session:
        repo = SyncRepository(session)
        await repo.enqueue(
            request_key("get_game_box_score", arguments),
            "get_game_box_score",
            arguments,
        )
        await repo.enqueue("probe", "probe", {})

    async def rejected(_):
        raise SourceBackpressure(403, 3600, origin="nba_web")

    async def probe(_):
        return SnapshotInput(
            data_key="probe",
            kind="probe",
            payload={"ok": True},
            source="fixture",
            source_family="test",
            source_version="1",
            fetched_at=clock[0],
        )

    worker = BackgroundSyncWorker(
        {"get_game_box_score": rejected, "probe": probe}, session_factory=maker
    )
    assert await worker.run_once()
    assert await worker.run_once()
    async with maker() as session:
        repo = SyncRepository(session)
        pause = await repo.latest("source-pause:nba_web")
        assert datetime.fromisoformat(pause.payload["until"]) == clock[0] + timedelta(
            hours=1
        )
        assert await repo.latest("probe") is not None
        job = await session.scalar(
            select(SyncJob).where(SyncJob.operation == "get_game_box_score")
        )
        assert job.last_error == "source_http_403"
        assert job.next_attempt_at == (clock[0] + timedelta(hours=1)).replace(
            tzinfo=None
        )
    assert day

@pytest.mark.asyncio
async def test_live_protocol_activates_board_cadence_despite_scheduled_source(maker,clock):
    now=clock[0]
    day=await publish_board(maker,now,'scheduled',start=now+timedelta(hours=3))
    value=box().model_copy(update={'game_id':'0012600001','game_date':day,'status':'live'})
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key('get_game_box_score',{'game_id':'0012600001'}),
            kind='get_game_box_score',payload={'value':value.model_dump(mode='json')},
            source='fixture',source_family='test',source_version='1',
            fetched_at=now,game_status='live'))
    instance=scheduler_for(maker)
    instance._refresh=AsyncMock()
    await instance.tick()
    assert instance.daemon.state.value=='LIVE_ACTION'
    assert instance.next_delay<=30
    assert any(call.args[:2]==('get_scoreboard',{'game_date':day})
               for call in instance._refresh.call_args_list)


@pytest.mark.asyncio
async def test_missing_final_recovers_sparsely_then_closes(maker, clock):
    day = await publish_board(maker, clock[0], "final", age=600)
    scheduler = scheduler_for(maker)
    await scheduler.tick()
    assert scheduler.next_delay <= 60
    async with maker() as session:
        job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_game_box_score"))
        assert job is not None
    value = box("final").model_copy(update={"game_date":day})
    observation = SnapshotInput(data_key=request_key("get_game_box_score",{"game_id":value.game_id}),
        kind="get_game_box_score",payload={"value":value.model_dump(mode="json")},
        source="fixture",source_family="test",source_version="1",fetched_at=clock[0],
        game_status="final",coverage_status="complete")
    transport = AsyncMock(return_value=observation)
    worker = BackgroundSyncWorker({"get_game_box_score":transport},session_factory=maker)
    assert await worker.run_once()
    transport.assert_awaited_once()
    await scheduler.tick()
    clock[0] += timedelta(minutes=4)
    await scheduler.tick()
    await worker.run_once()
    transport.assert_awaited_once()


@pytest.mark.asyncio
async def test_final_recovery_retry_is_five_minutes_and_not_sliding(maker, clock):
    from bot.services.nba_web_boxscore import UnsynchronizedBoxScoreError
    await publish_board(maker,clock[0],"final",age=600)
    scheduler = scheduler_for(maker)
    await scheduler.tick()
    transport = AsyncMock(side_effect=UnsynchronizedBoxScoreError("mismatched totals"))
    worker = BackgroundSyncWorker({"get_game_box_score":transport},session_factory=maker)
    assert await worker.run_once()
    async with maker() as session:
        job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_game_box_score"))
        deadline = job.next_attempt_at
        assert deadline.replace(tzinfo=timezone.utc) == clock[0] + timedelta(minutes=5)
    clock[0] += timedelta(minutes=1)
    await scheduler.tick()
    assert not await worker.run_once()
    async with maker() as session:
        job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_game_box_score"))
        assert job.next_attempt_at == deadline
    transport.assert_awaited_once()
