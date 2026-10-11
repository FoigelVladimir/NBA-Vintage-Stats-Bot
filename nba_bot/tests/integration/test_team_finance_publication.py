"""Financial refreshes cannot replace last good data or call HTTP from screens."""
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import func, select

from test_local_stats_provider import maker
from bot.database.models import DataSnapshot, SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.schemas.sync import SnapshotInput
from bot.services.background_sync import BackgroundSyncWorker
from bot.services.finance import FinanceNotReady, finance_key
from bot.services.local_stats_provider import current_season


@pytest.mark.asyncio
async def test_unverified_finance_refresh_preserves_snapshot_and_defers_to_06_utc(maker):
    now=datetime.now(timezone.utc);season=current_season();key=finance_key(season)
    async with maker() as session:
        old=await SyncRepository(session).publish(SnapshotInput(data_key=key,kind="get_financial_ledger",
            payload={"value":{"season":season}},source="fixture",source_family="finance",
            source_version="test",fetched_at=now))
        await SyncRepository(session).enqueue(key,"get_financial_ledger",{"season":season})
    handler=AsyncMock(side_effect=FinanceNotReady("missing accounting"))
    worker=BackgroundSyncWorker({"get_financial_ledger":handler},session_factory=maker)
    assert await worker.run_once()
    async with maker() as session:
        latest=await SyncRepository(session).latest(key)
        job=await session.scalar(select(SyncJob).where(SyncJob.data_key==key))
        assert latest.snapshot_id==old[0]
        assert await session.scalar(select(func.count()).select_from(DataSnapshot))==1
        assert job.state=="failed" and job.last_error=="finance_accounting_unverified"
        assert job.next_attempt_at.hour==6 and job.next_attempt_at.minute==0


@pytest.mark.asyncio
async def test_local_finance_screens_do_not_fetch_or_reopen_jobs(maker,monkeypatch):
    import bot.services.finance_source as source
    import bot.database.session as database_session
    monkeypatch.setattr(database_session, "get_session", maker)
    from bot.services.finance import read_finance,team_finance_card_block
    forbidden=AsyncMock(side_effect=AssertionError("network on screen path"))
    monkeypatch.setattr(source,"fetch_team_aggregates",forbidden)
    assert await read_finance(current_season()) is None
    assert "пока не опубликованы" in await team_finance_card_block(1610612738)
    forbidden.assert_not_awaited()
    async with maker() as session:
        assert await session.scalar(select(func.count()).select_from(SyncJob))==0


@pytest.mark.asyncio
async def test_daily_finance_attempt_does_not_starve_or_repeat_in_same_cycle(maker,monkeypatch):
    from bot.config import config
    from bot.services.coverage_schedule import DailyCoverageScheduler
    from bot.services.local_stats_provider import LocalStatsProvider
    monkeypatch.setattr(config,"finance_source","hoopshype")
    scheduler=DailyCoverageScheduler(LocalStatsProvider(session_factory=maker))
    await scheduler.tick(force=True)
    async with maker() as session:
        repo=SyncRepository(session)
        job=await repo.claim('finance-test',operations=frozenset({'get_financial_ledger'}))
        assert job is not None
        await repo.finish(job,error_code=None)
    await scheduler.tick(force=True)
    async with maker() as session:
        row=await session.scalar(select(SyncJob).where(SyncJob.operation=='get_financial_ledger'))
        assert row.state=='completed'
