import asyncio
import json
import threading

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from bot.database.read_session import ShortReadSession
from tests.load.cpu_profile import CPUProfile


def main_cpu_work():
    return sum(number*number for number in range(10000))


def worker_cpu_work():
    return sum(number+1 for number in range(10000))


@pytest.mark.asyncio
async def test_profile_separates_threads_stops_and_restores_read_method(tmp_path):
    profile = CPUProfile()
    original = ShortReadSession._read
    try:
        profile.start()
        thread = threading.Thread(target=worker_cpu_work)
        thread.start()
        main_cpu_work()
        await asyncio.to_thread(thread.join)
        await asyncio.sleep(.12)
        await profile.stop()
        assert ShortReadSession._read is original
        assert not profile.listeners and profile.loop_task.done()
        main = profile.yappi.get_func_stats(tag=profile.main_tag)
        assert any(s.name == "main_cpu_work" for s in main)
        assert not any(s.name == "worker_cpu_work" for s in main)
        assert any(s.name == "worker_cpu_work" for s in profile.yappi.get_func_stats())
        profile.dump(tmp_path)
        evidence = json.loads((tmp_path / "cpu-profile.json").read_text())
        assert evidence["started"] and evidence["stopped"]
        assert evidence["loop_lag"]["count"] >= 1
        assert evidence["greenlet_context_count"] >= 2
        assert (tmp_path / "cpu-main.pstats").exists()
        assert (tmp_path / "cpu-runtime.pstats").exists()
    finally:
        await profile.stop()
        profile.yappi.clear_stats()


@pytest.mark.asyncio
async def test_read_and_sql_durations_include_failure_but_exclude_shutdown(tmp_path):
    engine = create_async_engine("sqlite+aiosqlite:///"+(tmp_path / "diagnostic.sqlite").as_posix())
    profile = CPUProfile()
    try:
        # Warm engine setup before the measured interval, as in the stand.
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        profile.start()
        async with ShortReadSession(bind=engine) as reader:
            assert await reader.scalar(text("SELECT :value"), {"value": "DO_NOT_PERSIST"}) == "DO_NOT_PERSIST"
            with pytest.raises(Exception, match="missing_table"):
                await reader.execute(text("SELECT * FROM missing_table"))
        await profile.stop()
        count = profile.reads.count
        async with ShortReadSession(bind=engine) as reader:
            assert await reader.scalar(text("SELECT 2")) == 2
        assert profile.reads.count == count == 2
        assert profile.sql.count == 2 and profile.sql_errors == 1
        profile.dump(tmp_path)
        raw = (tmp_path / "cpu-profile.json").read_text()
        assert "DO_NOT_PERSIST" not in raw and "missing_table" not in raw
        evidence = json.loads(raw)
        assert evidence["buffered_reads"]["total_seconds"] > 0
        assert evidence["sql"]["total_seconds"] > 0
    finally:
        await profile.stop()
        await engine.dispose()
        profile.yappi.clear_stats()
