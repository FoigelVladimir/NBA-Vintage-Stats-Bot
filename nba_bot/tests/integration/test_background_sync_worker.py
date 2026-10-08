"""Worker publishes outside UI, isolates source failures and resumes cancelled work."""
import asyncio
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.database.base import Base
from bot.database.models import SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.database.writer import AsyncDatabaseWriter
from bot.schemas.sync import SnapshotInput
from bot.services.background_sync import BackgroundSyncWorker


@pytest_asyncio.fixture
async def maker(tmp_path, monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///" + (tmp_path / "worker.sqlite").as_posix())
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    writer = AsyncDatabaseWriter(factory)
    import bot.database.session as production
    monkeypatch.setattr(production, "engine", engine)
    monkeypatch.setattr(production, "db_writer", writer)
    writer.start()
    try:
        yield factory
    finally:
        await writer.stop()
        await engine.dispose()


def snapshot(key="test:1", **changes):
    now = datetime.now(timezone.utc)
    values = dict(data_key=key, kind="test", payload={"value": 42}, source="reference",
        source_version="1", source_family="test", fetched_at=now,
        fresh_until=now + timedelta(seconds=60), coverage_status="partial")
    values.update(changes)
    return SnapshotInput(**values)


async def enqueue(maker, key="test:1", operation="fetch", priority=10):
    async with maker() as session:
        return await SyncRepository(session).enqueue(key, operation, {}, priority=priority)


@pytest.mark.asyncio
async def test_internal_historical_team_id_never_reaches_transport(maker):
    from unittest.mock import AsyncMock
    transport = AsyncMock()
    async with maker() as session:
        await SyncRepository(session).enqueue('internal:1', 'get_team_roster', {'team_id': -123})
    worker = BackgroundSyncWorker({'get_team_roster': transport}, session_factory=maker)
    assert await worker.run_once()
    transport.assert_not_awaited()
    async with maker() as session:
        job = await session.scalar(select(SyncJob))
        assert job.state == 'failed'
        assert job.last_error == 'internal_team_id'


@pytest.mark.asyncio
async def test_success_publishes_and_survives_new_session(maker):
    calls = []
    async def fetch(args):
        calls.append(args)
        return snapshot()
    await enqueue(maker)
    invalidated = []
    async def invalidate(key):
        invalidated.append(key)
    worker = BackgroundSyncWorker({"fetch": fetch}, session_factory=maker, invalidate=invalidate)
    assert await worker.run_once()
    assert not await worker.run_once()
    async with maker() as session:
        assert (await SyncRepository(session).latest("test:1")).payload == {"value": 42}
        assert (await session.scalar(select(SyncJob))).state == "completed"
    assert calls == [{}] and invalidated == ["test:1"]


@pytest.mark.asyncio
async def test_live_lane_publishes_while_stats_request_waits(maker):
    entered, release = asyncio.Event(), asyncio.Event()
    async def slow(args):
        entered.set()
        await release.wait()
        return snapshot("slow")
    async def live(args):
        return snapshot("live")
    worker = BackgroundSyncWorker({"bio": slow, "box": live}, session_factory=maker,
        concurrency=2, live_operations=frozenset({"box"}))
    await enqueue(maker, key="slow", operation="bio")
    slow_task = asyncio.create_task(worker.run_once("0"))
    try:
        await asyncio.wait_for(entered.wait(), 2)
        await enqueue(maker, key="live", operation="box", priority=100)
        assert await asyncio.wait_for(worker.run_once("1"), 2)
        async with maker() as session:
            assert (await SyncRepository(session).latest("live")).payload == {"value": 42}
        assert not slow_task.done()
        await enqueue(maker, key="another-bio", operation="bio")
        assert not await worker.run_once("1")
    finally:
        release.set()
        await slow_task


@pytest.mark.asyncio
async def test_source_error_preserves_snapshot_and_other_jobs_run(maker):
    async with maker() as session:
        old, _, _ = await SyncRepository(session).publish(snapshot())
    async def failing(args):
        raise TimeoutError("secret credential must not be persisted")
    async def other(args):
        return snapshot("test:2")
    await enqueue(maker, operation="fail", priority=100)
    await enqueue(maker, key="test:2", operation="other")
    worker = BackgroundSyncWorker({"fail": failing, "other": other}, session_factory=maker)
    assert await worker.run_once()
    assert await worker.run_once()
    async with maker() as session:
        assert (await SyncRepository(session).latest("test:1")).snapshot_id == old
        row = await session.scalar(select(SyncJob).where(SyncJob.data_key == "test:1"))
        assert row.state == "pending" and row.last_error == "TimeoutError"
        assert (await SyncRepository(session).latest("test:2")) is not None


@pytest.mark.asyncio
async def test_cancelled_worker_releases_job_without_consuming_retry(maker):
    entered = asyncio.Event()
    async def blocked(args):
        entered.set()
        await asyncio.Event().wait()
    await enqueue(maker)
    worker = BackgroundSyncWorker({"fetch": blocked}, session_factory=maker)
    worker.start()
    await asyncio.wait_for(entered.wait(), 2)
    worker.start()  # idempotent lifecycle
    assert len(worker._tasks) == 1
    await worker.shutdown()
    async with maker() as session:
        row = await session.scalar(select(SyncJob))
        assert row.state == "pending" and row.attempts == 0 and row.lease_owner is None
    async def recovered(args):
        return snapshot()
    restarted = BackgroundSyncWorker({"fetch": recovered}, session_factory=maker)
    assert await restarted.run_once()
    async with maker() as session:
        assert (await SyncRepository(session).latest("test:1")) is not None


@pytest.mark.asyncio
async def test_unknown_operation_is_terminal_without_invoking_any_source(maker):
    await enqueue(maker, operation="unregistered")
    worker = BackgroundSyncWorker({}, session_factory=maker)
    assert await worker.run_once()
    async with maker() as session:
        row = await session.scalar(select(SyncJob))
        assert row.state == "failed" and row.last_error == "unsupported_operation"


@pytest.mark.asyncio
async def test_wrong_snapshot_key_never_publishes(maker):
    async def wrong(args):
        return snapshot("someone-else")
    await enqueue(maker)
    worker = BackgroundSyncWorker({"fetch": wrong}, session_factory=maker, max_attempts=1)
    await worker.run_once()
    async with maker() as session:
        assert await SyncRepository(session).latest("someone-else") is None
        assert (await session.scalar(select(SyncJob))).state == "failed"


@pytest.mark.asyncio
async def test_timeout_and_incomplete_response_do_not_destroy_full_data(maker):
    async with maker() as session:
        old, _, _ = await SyncRepository(session).publish(snapshot(coverage_status="complete"))
    async def partial(args):
        return snapshot()
    await enqueue(maker)
    worker = BackgroundSyncWorker({"fetch": partial}, session_factory=maker)
    await worker.run_once()
    async with maker() as session:
        assert (await SyncRepository(session).latest("test:1")).snapshot_id == old
        row = await session.scalar(select(SyncJob))
        assert row.state == "pending" and row.last_error == "less_complete_response"


@pytest.mark.asyncio
async def test_stolen_lease_cannot_publish_late_result(maker):
    async with maker() as session:
        repo = SyncRepository(session)
        await repo.enqueue("test:1", "fetch", {})
        old = await repo.claim("old", lease_seconds=1)
        # A reclaimed claim has a different token even for the same process owner.
        future = datetime.now(timezone.utc) + timedelta(seconds=2)
        new = await repo.claim("new", at=future)
        _, accepted, reason = await repo.publish(snapshot(), job=old)
        assert not accepted and reason == "lease_lost"
        assert await repo.latest("test:1") is None
        assert await repo.finish(new)
