"""A burst of identical refreshes must not become a burst of writer jobs."""

import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from bot.database import session as application_database
from bot.database.base import Base
from bot.database.models import SyncJob
from bot.database.read_session import ShortReadSession
from bot.database.repositories.sync import SyncRepository, _enqueue_tasks
from bot.database.writer import AsyncDatabaseWriter


@pytest.mark.asyncio
async def test_refresh_burst_is_one_write_with_cancellation_priority_and_backoff(tmp_path, monkeypatch):
    url = "sqlite+aiosqlite:///" + (tmp_path / "refresh.sqlite").as_posix()
    reader_engine = create_async_engine(url, pool_size=5, max_overflow=0)
    writer_engine = create_async_engine(url, pool_size=1, max_overflow=0)
    readers = async_sessionmaker(reader_engine, class_=ShortReadSession,
                                info={"use_database_writer": True})
    writers = async_sessionmaker(writer_engine, class_=AsyncSession, expire_on_commit=False)
    writer = AsyncDatabaseWriter(writers)
    monkeypatch.setattr(application_database, "db_writer", writer)
    release = asyncio.Event()
    blocked = asyncio.Event()
    callers = []
    try:
        async with writer_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        writer.start()

        async def blocking_job(session):
            blocked.set()
            await release.wait()

        await writer.submit(blocking_job, wait=False)
        await blocked.wait()

        async def enqueue(priority=20, **kwargs):
            async with readers() as session:
                return await SyncRepository(session).enqueue("same-key", "operation",
                    {"player_id": 1}, priority=priority, **kwargs)

        callers = [asyncio.create_task(enqueue()) for _ in range(100)]
        for _ in range(1000):
            if writer._queue.qsize() == 1 and len(_enqueue_tasks.get(reader_engine, {})) == 1:
                await asyncio.sleep(.05)
                break
            await asyncio.sleep(.005)
        assert writer._queue.qsize() == 1
        callers[0].cancel()
        release.set()
        results = await asyncio.gather(*callers, return_exceptions=True)
        await writer._queue.join()
        assert isinstance(results[0], asyncio.CancelledError)
        ids = results[1:]
        assert len(set(ids)) == 1 and isinstance(ids[0], int)
        assert writer.completed_jobs == 2  # blocker and the one durable enqueue
        assert not _enqueue_tasks[reader_engine]
        before = writer.completed_jobs
        assert await enqueue() == ids[0]
        assert writer.completed_jobs == before
        assert await enqueue(priority=90) == ids[0]
        async with readers() as session:
            assert await session.scalar(select(SyncJob.priority)) == 90
            with pytest.raises(ValueError, match="different operation"):
                await SyncRepository(session).enqueue("same-key", "other", {})

        retry = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)

        async def failed_job(session):
            await session.execute(update(SyncJob).values(state="failed", next_attempt_at=retry))

        await writer.submit(failed_job, wait=True)
        await writer._queue.join()
        before = writer.completed_jobs
        assert await enqueue(retry_failed=True, respect_retry_at=True) == ids[0]
        assert writer.completed_jobs == before
        async with readers() as session:
            row = await session.scalar(select(SyncJob))
            assert row.state == "failed" and row.next_attempt_at == retry
        await writer.stop()
        with pytest.raises(RuntimeError, match="not accepting"):
            await enqueue()
    finally:
        release.set()
        await asyncio.gather(*callers, return_exceptions=True)
        await writer.stop()
        await reader_engine.dispose()
        await writer_engine.dispose()
