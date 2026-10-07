"""Persistent poison jobs fail terminally without invoking source handlers."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock
import pytest
from sqlalchemy import select, func
from bot.database.models import SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.security.validation import InvalidRequest
from bot.services.background_sync import BackgroundSyncWorker
from tests.integration.test_background_sync_worker import maker


@pytest.mark.parametrize('operation,args', [
    ('get_scoreboard', {'game_date': '2026-02-30'}),
    ('get_player_bio', {'player_id': -1}),
    ('get_team_roster', {'team_id': 2**63, 'season': '2026-27'}),
])
async def test_bad_enqueue_and_saved_job(maker, operation, args):
    async with maker() as session:
        with pytest.raises(InvalidRequest):
            await SyncRepository(session).enqueue('bad', operation, args)
        assert await session.scalar(select(func.count(SyncJob.id))) == 0
        # Simulate an old persisted job created before validation was introduced.
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        session.add(SyncJob(data_key='bad', operation=operation, arguments=args,
            state='pending', priority=10, attempts=0, created_at=now, updated_at=now, next_attempt_at=now))
        await session.commit()
    handler = AsyncMock()
    worker = BackgroundSyncWorker({operation: handler}, session_factory=maker)
    assert await worker.run_once()
    assert not await worker.run_once()
    handler.assert_not_called()
    async with maker() as session:
        job = await session.scalar(select(SyncJob))
        assert job.state == 'failed'
        assert job.attempts == 1
        assert job.last_error == 'InvalidRequest'
