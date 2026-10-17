import asyncio

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.database.native_reads import shutdown_native_reads
from bot.database.read_session import ShortReadSession
from bot.services.local_stats_provider import LocalStatsProvider


@pytest.mark.asyncio
async def test_activity_coalesces_only_pending_and_preserves_unknown_identity(tmp_path, monkeypatch):
    engine = create_async_engine('sqlite+aiosqlite:///' + (tmp_path / 'activity.sqlite').as_posix())
    async with engine.begin() as connection:
        await connection.execute(text('CREATE TABLE players (id INTEGER PRIMARY KEY, is_active BOOLEAN)'))
        await connection.execute(text('INSERT INTO players VALUES (1,1),(2,0),(3,NULL)'))
    factory = async_sessionmaker(engine, class_=ShortReadSession)
    provider = LocalStatsProvider(session_factory=factory)
    entered, release = asyncio.Event(), asyncio.Event()
    calls = []
    original = ShortReadSession._read
    async def delayed(self, method, *args, **kwargs):
        calls.append(True)
        entered.set()
        await release.wait()
        return await original(self, method, *args, **kwargs)
    monkeypatch.setattr(ShortReadSession, '_read', delayed)
    tasks = [asyncio.create_task(provider._player_activity(1)) for _ in range(10)]
    try:
        await asyncio.wait_for(entered.wait(), 2)
        tasks[0].cancel()
        release.set()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        assert isinstance(results[0], asyncio.CancelledError)
        assert results[1:] == [(True,)] * 9 and len(calls) == 1
        async with engine.begin() as connection:
            await connection.execute(text('UPDATE players SET is_active=0 WHERE id=1'))
        assert await provider._player_activity(1) == (False,)
        assert await provider._player_activity(2) == (False,)
        assert await provider._player_activity(3) == (None,)
        assert await provider._player_activity(4) is None
        assert len(calls) == 5
        assert not provider._shared_reads.pending
    finally:
        release.set()
        await asyncio.gather(*tasks, return_exceptions=True)
        await shutdown_native_reads(engine)
        await engine.dispose()
