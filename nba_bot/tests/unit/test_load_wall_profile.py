import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from functools import partial
from threading import Event
from time import perf_counter

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from bot.database.read_session import ShortReadSession
from bot.services import shared_reads
from tests.load.wall_profile import WallProfile
from bot.domain.pending_reads import PendingReads


@pytest.mark.asyncio
async def test_pool_wait_is_separate_from_sql_and_concurrent_reads_restore_hooks(tmp_path):
    engine = create_async_engine("sqlite+aiosqlite:///"+(tmp_path / "wall.sqlite").as_posix(),
                                 pool_size=1, max_overflow=0)
    original_read, original_copy = ShortReadSession._read, shared_reads.copy_screen_value
    profile = WallProfile()
    holder = await engine.connect()
    await holder.execute(text("SELECT 1"))
    readers_started = asyncio.Event()
    started_count = 0

    async def read(value):
        nonlocal started_count
        async with ShortReadSession(bind=engine, info={'native_reads': False}) as reader:
            started_count += 1
            if started_count == 2:
                readers_started.set()
            return await reader.scalar(text("SELECT :value"), {"value": value})

    tasks = []
    try:
        profile.start()
        tasks = [asyncio.create_task(read(value)) for value in (11, 22)]
        await asyncio.wait_for(readers_started.wait(), timeout=5)
        # Windows' coarse event-loop clock can complete sleep(.05) before
        # 50 ms of perf_counter time. Keep both real pool waiters blocked for
        # the asserted duration rather than weakening the timing assertion.
        deadline = perf_counter() + .05
        while perf_counter() < deadline:
            await asyncio.sleep(.005)
        assert profile.sql.count == 0
        await holder.close()
        assert await asyncio.gather(*tasks) == [11, 22]
        shared_reads.copy_screen_value({"value": [1]})
        await asyncio.sleep(.12)
        await profile.stop()
        assert ShortReadSession._read is original_read
        assert shared_reads.copy_screen_value is original_copy
        assert not profile.listeners and profile.loop_task.done()
        assert profile.current.get() is None
        assert profile.reads.count == profile.before_sql.count == profile.after_sql.count == 2
        assert profile.before_sql.total >= .09
        assert profile.sql.count == 2 and profile.sql.total < profile.before_sql.total
        assert profile.copy.count == 1
        await read(33)
        shared_reads.copy_screen_value({"value": [2]})
        assert profile.reads.count == 2 and profile.copy.count == 1
        profile.dump(tmp_path)
        evidence = json.loads((tmp_path / "wall-profile.json").read_text())
        assert evidence["diagnostic_only"] and evidence["stopped"]
        assert evidence["loop_lag"]["count"] >= 1
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await holder.close()
        await profile.stop()
        await engine.dispose()


@pytest.mark.asyncio
async def test_failed_sql_is_measured_without_text_or_values(tmp_path):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    profile = WallProfile()
    try:
        profile.start()
        async with ShortReadSession(bind=engine, info={'native_reads': False}) as reader:
            assert await reader.scalar(text("SELECT :secret"), {"secret": "DO_NOT_PERSIST"}) == "DO_NOT_PERSIST"
            with pytest.raises(Exception, match="missing_table"):
                await reader.scalar(text("SELECT * FROM missing_table"))
        await profile.stop()
        assert profile.reads.count == 2 and profile.sql.count == 2 and profile.sql_errors == 1
        profile.dump(tmp_path)
        raw = (tmp_path / "wall-profile.json").read_text()
        assert "missing_table" not in raw and "DO_NOT_PERSIST" not in raw and "SELECT" not in raw
    finally:
        await profile.stop()
        await engine.dispose()


@pytest.mark.asyncio
async def test_cancelled_pool_wait_is_counted_without_sql_or_leaked_context(tmp_path):
    engine = create_async_engine("sqlite+aiosqlite:///"+(tmp_path / "cancel.sqlite").as_posix(),
                                 pool_size=1, max_overflow=0)
    holder = await engine.connect()
    profile = WallProfile()
    task = None

    async def read():
        async with ShortReadSession(bind=engine, info={'native_reads': False}) as reader:
            return await reader.scalar(text("SELECT 1"))

    try:
        profile.start()
        task = asyncio.create_task(read())
        await asyncio.sleep(.03)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert profile.reads.count == 1 and profile.before_sql.count == profile.sql.count == 0
        assert profile.current.get() is None
    finally:
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await profile.stop()
        await holder.close()
        await engine.dispose()


@pytest.mark.asyncio
async def test_worker_queue_and_pending_names_restore_without_arguments(tmp_path, monkeypatch):
    executor = ThreadPoolExecutor(max_workers=1)
    loop = asyncio.get_running_loop()
    submissions = 0
    queued_submitted = asyncio.Event()

    async def local_thread(function, *args, **kwargs):
        nonlocal submissions
        future = loop.run_in_executor(executor, partial(copy_context().run, function, *args, **kwargs))
        submissions += 1
        if submissions == 2:
            queued_submitted.set()
        return await future

    monkeypatch.setattr(asyncio, "to_thread", local_thread)
    original_pending = PendingReads.run
    profile = WallProfile()
    started, finish = asyncio.Event(), Event()
    tasks = []

    def hold():
        loop.call_soon_threadsafe(started.set)
        assert finish.wait(2)
        return 11

    def queued():
        return 22

    async def read():
        return {"value": [1]}

    try:
        profile.start()
        tasks.append(asyncio.create_task(asyncio.to_thread(hold)))
        await started.wait()
        tasks.append(asyncio.create_task(asyncio.to_thread(queued)))
        await asyncio.wait_for(queued_submitted.wait(), 1)
        # Windows loop-clock resolution can fire a short sleep early. Measure
        # the intended queue hold with the same high-resolution clock as the
        # profiler, after the second task has actually entered the executor.
        deadline = perf_counter() + .05
        while (remaining := deadline - perf_counter()) > 0:
            await asyncio.sleep(max(.001, remaining))
        finish.set()
        assert await asyncio.gather(*tasks) == [11, 22]
        assert await PendingReads().run(("get_demo", "DO_NOT_PERSIST"), read) == {"value": [1]}
        await profile.stop()
        assert asyncio.to_thread is local_thread and PendingReads.run is original_pending
        metrics = profile.thread_work[queued.__qualname__]
        assert metrics["queue"].maximum >= .04 and metrics["execution"].count == 1
        assert metrics["delivery"].count == 1
        assert profile.pending_work["get_demo"].count == 1
        profile.dump(tmp_path)
        raw = (tmp_path / "wall-profile.json").read_text()
        assert "DO_NOT_PERSIST" not in raw
    finally:
        finish.set()
        await asyncio.gather(*tasks, return_exceptions=True)
        await profile.stop()
        executor.shutdown(wait=True)
