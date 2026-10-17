import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from threading import Event, Lock
from types import SimpleNamespace

import pytest

from bot.database import archive_read_repository
from bot.schemas.stats import PlayerBioDTO
from bot.services.local_stats_provider import LocalStatsProvider
from bot.services.screen_data_status import append_data_status, note_read, screen_reads


@pytest.mark.asyncio
@pytest.mark.parametrize('status,active', [('active', True), ('retired', False), ('unknown', None)])
async def test_bio_parallel_reads_keep_status_source_and_screen_timestamp(monkeypatch, status, active):
    loop = asyncio.get_running_loop()
    ready, thread_ready, lock = asyncio.Event(), Event(), Lock()
    started = set()

    def arrive(name):
        with lock:
            started.add(name)
            if len(started) == 3:
                thread_ready.set()
                loop.call_soon_threadsafe(ready.set)

    evidence = SimpleNamespace(status=status, source_url='https://example.com/status',
                               effective_at='2026-10-01')
    closed = []

    class Session:
        async def get(self, model, player_id):
            arrive('status')
            await asyncio.wait_for(ready.wait(), 2)
            return evidence

    @asynccontextmanager
    async def factory():
        try:
            yield Session()
        finally:
            closed.append(True)

    original = PlayerBioDTO(player_id=7, name='Fixture', is_active=True,
                            photo_url='https://example.com/photo')

    async def observation(operation, arguments):
        arrive('bio')
        await asyncio.wait_for(ready.wait(), 2)
        note_read(SimpleNamespace(payload={}, fetched_at=datetime(2026, 10, 1, tzinfo=timezone.utc)))
        return original

    def draft(player_id):
        arrive('draft')
        assert thread_ready.wait(2), 'Independent reads were serialized'
        return '2000 · round 1'

    monkeypatch.setattr(archive_read_repository, 'get_player_archive_draft', draft)
    provider = LocalStatsProvider(session_factory=factory)
    monkeypatch.setattr(provider, '_read_observation', observation)
    token = screen_reads.set(())
    try:
        result = await asyncio.wait_for(provider.get_player_bio(7), 3)
        assert started == {'bio', 'status', 'draft'} and closed == [True]
        assert result.is_active is active and result.nba_status == status
        assert result.status_source == evidence.source_url
        assert result.status_effective_at == evidence.effective_at
        assert result.draft == '2000 · round 1'
        assert original.is_active is True and original.nba_status is None
        assert '01.10.2026 03:00:00 МСК' in append_data_status('Fixture')
    finally:
        screen_reads.reset(token)


@pytest.mark.asyncio
async def test_cancelled_bio_read_closes_owned_status_session(monkeypatch):
    started, observation_closed, session_closed = asyncio.Event(), asyncio.Event(), asyncio.Event()
    waiting = set()

    async def block(name):
        waiting.add(name)
        if len(waiting) == 2:
            started.set()
        await asyncio.Event().wait()

    class Session:
        async def get(self, model, player_id):
            await block('status')

    @asynccontextmanager
    async def factory():
        try:
            yield Session()
        finally:
            session_closed.set()

    async def observation(operation, arguments):
        try:
            await block('bio')
        finally:
            observation_closed.set()

    provider = LocalStatsProvider(session_factory=factory)
    monkeypatch.setattr(provider, '_read_observation', observation)
    monkeypatch.setattr(archive_read_repository, 'get_player_archive_draft', lambda player_id: None)
    task = asyncio.create_task(provider.get_player_bio(7))
    try:
        await asyncio.wait_for(started.wait(), 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await asyncio.wait_for(session_closed.wait(), 2)
        await asyncio.wait_for(observation_closed.wait(), 2)
        assert not provider._shared_reads.pending
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
