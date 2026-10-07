"""User quota/reserve checks execute inside the production writer transaction."""
import asyncio
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, func
import pytest
from bot.database.models import SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.schemas.sync import SnapshotInput
from bot.security.admission import AdmissionDenied, RequestAdmission, WindowBudget, request_admission
from bot.services.local_stats_provider import LocalStatsProvider, request_key
from tests.integration.test_local_stats_provider import maker
from tests.unit.test_security_admission import Clock


async def enqueue(maker, key, **kwargs):
    async with maker() as session:
        return await SyncRepository(session, **kwargs).enqueue(key, 'fixture', {})


async def test_serialized_user_budget_dedup_and_restart(maker):
    clock = Clock()
    budget = WindowBudget(2, clock=clock)
    token = request_admission.set(RequestAdmission(('user', 1), budget))
    try:
        await asyncio.gather(*(enqueue(maker, 'same') for _ in range(20)))
        assert len(budget.entries[('user', 1)]) == 1
        await enqueue(maker, 'second')
        with pytest.raises(AdmissionDenied):
            await enqueue(maker, 'third')
        async with maker() as session:
            repo = SyncRepository(session)
            job = await repo.claim('worker')
            await repo.finish(job)
        with pytest.raises(AdmissionDenied):
            await enqueue(maker, job.data_key)
        clock.now = 60
        await enqueue(maker, job.data_key)
    finally:
        request_admission.reset(token)
    # Different user and background service do not share this quota.
    token = request_admission.set(RequestAdmission(('user', 2), budget))
    try:
        await enqueue(maker, 'user2')
    finally:
        request_admission.reset(token)
    await enqueue(maker, 'background')


async def test_background_reserve_and_existing_active_job(maker):
    token = request_admission.set(RequestAdmission(('user', 1), WindowBudget(100)))
    try:
        for i in range(9):
            await enqueue(maker, str(i), max_pending_jobs=10)
        with pytest.raises(AdmissionDenied):
            await enqueue(maker, 'user-overflow', max_pending_jobs=10)
        await enqueue(maker, '0', max_pending_jobs=10)
    finally:
        request_admission.reset(token)
    await enqueue(maker, 'service-reserve', max_pending_jobs=10)
    with pytest.raises(AdmissionDenied):
        await enqueue(maker, 'service-overflow', max_pending_jobs=10)
    async with maker() as session:
        assert await session.scalar(select(func.count(SyncJob.id))) == 10


async def test_stale_snapshot_still_served_when_refresh_denied(maker):
    clock = Clock()
    budget = WindowBudget(1, clock=clock)
    assert budget.take(('user', 1))
    now = datetime.now(timezone.utc) - timedelta(minutes=10)
    args = {'game_date': '2026-10-06'}
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key('get_scoreboard', args), kind='get_scoreboard',
            payload={'value': {'date_str': args['game_date'], 'games': []}},
            source='fixture', source_version='1', source_family='test', fetched_at=now,
            fresh_until=now + timedelta(seconds=60)))
    token = request_admission.set(RequestAdmission(('user', 1), budget))
    try:
        board = await LocalStatsProvider(session_factory=maker).get_scoreboard(args['game_date'])
        assert board.date_str == args['game_date']
        async with maker() as session:
            assert await session.scalar(select(func.count(SyncJob.id))) == 0
    finally:
        request_admission.reset(token)


async def test_failed_job_only_spends_budget_when_explicitly_restarted(maker):
    async with maker() as session:
        repo = SyncRepository(session)
        await repo.enqueue('failed', 'fixture', {})
        job = await repo.claim('worker')
        await repo.finish(job, error_code='failure', max_attempts=1)
    budget = WindowBudget(1)
    token = request_admission.set(RequestAdmission(('user', 1), budget))
    try:
        async with maker() as session:
            repo = SyncRepository(session)
            await repo.enqueue('failed', 'fixture', {})
            assert not budget.entries
            await repo.enqueue('failed', 'fixture', {}, retry_failed=True)
            assert len(budget.entries[('user', 1)]) == 1
            await repo.enqueue('failed', 'fixture', {}, retry_failed=True)
            assert len(budget.entries[('user', 1)]) == 1
    finally:
        request_admission.reset(token)


async def test_concurrent_distinct_jobs_cannot_overspend(maker):
    budget = WindowBudget(2)
    token = request_admission.set(RequestAdmission(('user', 1), budget))
    try:
        results = await asyncio.gather(*(enqueue(maker, f'unique:{i}') for i in range(20)), return_exceptions=True)
        assert sum(isinstance(r, AdmissionDenied) for r in results) == 18
        async with maker() as session:
            assert await session.scalar(select(func.count(SyncJob.id))) == 2
    finally:
        request_admission.reset(token)


async def test_explicit_refresh_refusal_preserves_readable_snapshot_and_honest_status(maker):
    from bot.services.screen_data_status import append_data_status, screen_reads
    args = {'game_date': '2026-10-06'}
    now = datetime.now(timezone.utc)
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key('get_scoreboard', args), kind='get_scoreboard',
            payload={'value': {'date_str': args['game_date'], 'games': []}},
            source='fixture', source_version='1', source_family='test', fetched_at=now,
            fresh_until=now + timedelta(seconds=60)))
    budget = WindowBudget(1)
    budget.take(('user', 1))
    token = request_admission.set(RequestAdmission(('user', 1), budget))
    reads = screen_reads.set(())
    try:
        local = LocalStatsProvider(session_factory=maker)
        assert await local.refresh('get_scoreboard', args, retry_failed=True) is False
        assert (await local.get_scoreboard(args['game_date'])).date_str == args['game_date']
        status = append_data_status('Saved screen')
        assert 'Лимит' in status
        assert 'в очереди' not in status
    finally:
        request_admission.reset(token)
        screen_reads.reset(reads)
