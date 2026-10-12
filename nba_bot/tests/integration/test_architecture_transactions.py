"""Session isolation, rollback and bounded evidence retention."""

from datetime import timedelta

import pytest
from bot.database.models import DataSnapshot, Player
from bot.database.repositories.sync import SyncRepository
from bot.database.write_operations import write_transaction
from bot.database.writer import AsyncDatabaseWriter
from bot.schemas.sync import RetentionPolicy
from sqlalchemy import func, select
from tests.integration.test_durable_sync_storage import (
    NOW,
    observation,
)
from tests.integration.test_durable_sync_storage import (
    storage as storage,
)


@pytest.mark.asyncio
async def test_projection_failure_rolls_back_snapshot_and_derived_write(storage):
    async def failing_projection(session, value, snapshot_id, digest):
        session.add(
            Player(id=990001, full_name="Rollback", first_name="Roll", last_name="Back")
        )
        await session.flush()
        raise RuntimeError("projection failed")

    async with storage() as session:
        with pytest.raises(RuntimeError, match="projection failed"):
            await SyncRepository(session).publish(
                observation(), projector=failing_projection
            )
    async with storage() as session:
        assert await session.scalar(select(func.count()).select_from(DataSnapshot)) == 0
        assert await session.get(Player, 990001) is None


@pytest.mark.asyncio
async def test_nested_repository_mutation_cannot_commit_before_job_finishes(storage):
    writer = AsyncDatabaseWriter(storage)
    writer.start()

    async def add_player(session):
        session.add(
            Player(
                id=990002, full_name="Nested", first_name="Nested", last_name="Write"
            )
        )

    async def failed_job(session):
        await write_transaction(session, add_player)
        await session.flush()
        raise ValueError("later projection failed")

    try:
        with pytest.raises(ValueError, match="later projection failed"):
            await writer.submit(failed_job, wait=True)
        async with storage() as session:
            assert await session.get(Player, 990002) is None
    finally:
        await writer.stop()


@pytest.mark.asyncio
async def test_fifo_writer_uses_new_sessions_and_survives_failed_job(storage):
    writer = AsyncDatabaseWriter(storage)
    writer.start()
    sessions = []
    order = []

    async def first(session):
        sessions.append(session)
        session.info["leaked"] = True
        order.append(1)

    async def failed(session):
        sessions.append(session)
        assert "leaked" not in session.info
        order.append(2)
        raise ValueError("expected failure")

    async def final(session):
        sessions.append(session)
        assert "leaked" not in session.info
        order.append(3)

    try:
        await writer.submit(first, wait=True)
        with pytest.raises(ValueError):
            await writer.submit(failed, wait=True)
        await writer.submit(final, wait=True)
        assert len({id(session) for session in sessions}) == 3
        assert order == [1, 2, 3]
        assert writer.last_wait_seconds >= 0
        assert writer.last_transaction_seconds >= 0
    finally:
        await writer.stop()


@pytest.mark.asyncio
async def test_cleanup_is_bounded_and_preserves_latest_snapshot(storage):
    async with storage() as session:
        repo = SyncRepository(session, RetentionPolicy(live_versions_per_key=1))
        for index in range(9):
            await repo.publish(observation(fetched_at=NOW + timedelta(seconds=index)))
        latest = await repo.latest("boxscore:0025000046")
        removed = await repo.cleanup(at=NOW + timedelta(seconds=30), batch_size=2)
        assert removed["versions"] == 2
        assert (
            await repo.latest("boxscore:0025000046")
        ).snapshot_id == latest.snapshot_id
        assert await session.scalar(select(func.count()).select_from(DataSnapshot)) == 7
