"""
tests/integration/test_sqlite_writer_concurrency.py
=====================================================
Stress-tests for AsyncDatabaseWriter: verifies that 200+ concurrent write
coroutines complete without ``OperationalError: database is locked`` and that
all rows are durably committed with correct values.

Architecture under test
-----------------------
* ``AsyncDatabaseWriter`` — single-writer queue (bot/database/writer.py)
* In-memory SQLite engine                  — isolated per test function
* ``UserPreference`` model                 — used as the write target
* Both fire-and-forget and ``wait=True``   — covered separately
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy import select, text
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from bot.database.base import Base
from bot.database.models import UserPreference
from bot.database.writer import AsyncDatabaseWriter

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture()
async def mem_engine():
    """Isolated in-memory SQLite engine (WAL not needed for :memory:)."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False, future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture()
async def mem_session_maker(mem_engine):
    """Session factory for the in-memory engine."""
    return async_sessionmaker(
        bind=mem_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


@pytest_asyncio.fixture()
async def writer(mem_session_maker) -> AsyncDatabaseWriter:
    """Start a fresh AsyncDatabaseWriter backed by the in-memory engine."""
    w = AsyncDatabaseWriter(mem_session_maker, maxsize=5_000)
    w.start()
    yield w
    await w.stop(timeout=15.0)


# ---------------------------------------------------------------------------
# Helper: build upsert statement for UserPreference
# ---------------------------------------------------------------------------

def _upsert_pref(user_id: int, team_id: int) -> object:
    """Return an SQLite INSERT … ON CONFLICT DO UPDATE statement."""
    now = datetime.now(timezone.utc)
    stmt = sqlite_insert(UserPreference).values(
        user_id=user_id,
        favorite_team_id=team_id,
        tz_offset_hours=3,
        updated_at=now,
    )
    return stmt.on_conflict_do_update(
        index_elements=[UserPreference.user_id],
        set_={
            "favorite_team_id": stmt.excluded.favorite_team_id,
            "updated_at": stmt.excluded.updated_at,
        },
    )


@pytest.mark.asyncio
async def test_cancelled_shutdown_stops_worker_and_resolves_waiters(writer):
    started = asyncio.Event()
    blocked = asyncio.Event()

    async def callback(session):
        started.set()
        await blocked.wait()

    waiter = asyncio.create_task(writer.submit(callback, wait=True))
    await started.wait()
    stopping = asyncio.create_task(writer.stop())
    await asyncio.sleep(0)
    stopping.cancel()
    try:
        with pytest.raises(asyncio.CancelledError):
            await stopping
        assert not writer.is_running
        with pytest.raises(RuntimeError, match="cancelled"):
            await asyncio.wait_for(waiter, timeout=1)
        await asyncio.wait_for(writer._queue.join(), timeout=1)
    finally:
        blocked.set()
        await writer.stop()
        await asyncio.gather(waiter, return_exceptions=True)


@pytest.mark.asyncio
async def test_writer_rejects_writes_after_shutdown(writer):
    await writer.stop()
    with pytest.raises(RuntimeError, match="not accepting"):
        await writer.execute(_upsert_pref(1, 1), wait=True)


@pytest.mark.asyncio
async def test_writer_timeout_resolves_active_and_pending_waiters(writer):
    started = asyncio.Event()
    waiting = asyncio.Event()

    async def blocked(session):
        started.set()
        await waiting.wait()

    active = asyncio.create_task(writer.submit(blocked, wait=True))
    await started.wait()
    queued = asyncio.create_task(writer.execute(_upsert_pref(2, 1), wait=True))
    await asyncio.sleep(0)
    await writer.stop(timeout=0.01)
    results = await asyncio.wait_for(asyncio.gather(active, queued, return_exceptions=True), 1)
    assert all(isinstance(result, RuntimeError) for result in results)
    await asyncio.wait_for(writer._queue.join(), 1)


@pytest.mark.asyncio
async def test_writer_connection_failure_does_not_strand_queue():
    @asynccontextmanager
    async def failed_session():
        raise RuntimeError("Cannot open write session")
        yield

    writer = AsyncDatabaseWriter(failed_session)
    writer.start()
    with pytest.raises(RuntimeError):
        await asyncio.wait_for(writer.execute(_upsert_pref(1, 1), wait=True), 1)
    with pytest.raises(RuntimeError, match="Cannot open write session"):
        await writer.stop()
    await asyncio.wait_for(writer._queue.join(), 1)


# ---------------------------------------------------------------------------
# Test 1 — 200 fire-and-forget writes, no locked errors, all rows present
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_200_concurrent_writes_no_lock(writer, mem_session_maker):
    """200 concurrent fire-and-forget writes must not raise database-is-locked."""
    N = 200

    async def _write_one(user_id: int) -> None:
        await writer.execute(_upsert_pref(user_id, team_id=1610612738))

    # Launch all coroutines simultaneously
    await asyncio.gather(*[_write_one(uid) for uid in range(1, N + 1)])

    # Give the worker loop a moment to drain (fire-and-forget has no future)
    await writer._queue.join()  # blocks until all task_done() calls are made

    # Verify every row landed in the DB
    async with mem_session_maker() as session:
        result = await session.execute(select(UserPreference))
        rows = result.scalars().all()

    assert len(rows) == N, (
        f"Expected {N} rows in user_preferences, got {len(rows)}"
    )
    stored_ids = {r.user_id for r in rows}
    assert stored_ids == set(range(1, N + 1))


# ---------------------------------------------------------------------------
# Test 2 — 200 awaitable writes: each caller gets a confirmed commit
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_200_awaitable_writes_all_committed(writer, mem_session_maker):
    """200 concurrent wait=True writes must all complete and be durable."""
    N = 200

    async def _write_one(user_id: int) -> None:
        await writer.execute(_upsert_pref(user_id, team_id=1610612747), wait=True)

    # All coroutines race to enqueue; each suspends until its commit is confirmed
    await asyncio.gather(*[_write_one(uid) for uid in range(1001, 1001 + N)])

    async with mem_session_maker() as session:
        result = await session.execute(select(UserPreference))
        rows = result.scalars().all()

    assert len(rows) == N
    stored_ids = {r.user_id for r in rows}
    assert stored_ids == set(range(1001, 1001 + N))


# ---------------------------------------------------------------------------
# Test 3 — execute_many: 50 batches of 4 statements each, all atomic
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_batched_execute_many_atomic(writer, mem_session_maker):
    """50 concurrent execute_many calls (4 upserts each) are each atomic."""
    BATCHES = 50
    PER_BATCH = 4

    async def _write_batch(base_uid: int) -> None:
        stmts = [_upsert_pref(base_uid + i, team_id=1610612744) for i in range(PER_BATCH)]
        await writer.execute_many(stmts, wait=True)

    await asyncio.gather(*[_write_batch(b * PER_BATCH + 2001) for b in range(BATCHES)])

    async with mem_session_maker() as session:
        result = await session.execute(select(UserPreference))
        rows = result.scalars().all()

    assert len(rows) == BATCHES * PER_BATCH


# ---------------------------------------------------------------------------
# Test 4 — data integrity: last write wins on the same user_id
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_last_write_wins_same_user(writer, mem_session_maker):
    """Concurrent overwrites to the same user_id must not corrupt data."""
    USER_ID = 9999
    WRITES = 100

    # Each coroutine writes a different team_id to the SAME user_id
    async def _write(team_id: int) -> None:
        await writer.execute(_upsert_pref(USER_ID, team_id=team_id), wait=True)

    await asyncio.gather(*[_write(t) for t in range(1, WRITES + 1)])

    async with mem_session_maker() as session:
        result = await session.execute(
            select(UserPreference).where(UserPreference.user_id == USER_ID)
        )
        row = result.scalar_one_or_none()

    # Exactly one row; team_id is some value between 1 and WRITES (no corruption)
    assert row is not None
    assert 1 <= row.favorite_team_id <= WRITES


# ---------------------------------------------------------------------------
# Test 5 — graceful shutdown drains in-flight queue
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_graceful_shutdown_drains_queue(mem_session_maker):
    """stop() must drain all enqueued jobs before exiting."""
    JOBS = 150
    w = AsyncDatabaseWriter(mem_session_maker, maxsize=5_000)
    w.start()

    # Enqueue JOBS fire-and-forget writes
    for uid in range(5001, 5001 + JOBS):
        await w.execute(_upsert_pref(uid, team_id=1610612738))

    # Graceful stop — should drain all JOBS before returning
    await w.stop(timeout=20.0)

    async with mem_session_maker() as session:
        result = await session.execute(select(UserPreference))
        rows = result.scalars().all()

    assert len(rows) == JOBS, (
        f"Expected {JOBS} rows after graceful shutdown, got {len(rows)}"
    )


# ---------------------------------------------------------------------------
# Test 6 — submit() custom callback path
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_submit_custom_callback(writer, mem_session_maker):
    """submit() with an arbitrary async callback must commit correctly."""
    USERS = 30

    async def _bulk_insert(session: AsyncSession) -> None:
        now = datetime.now(timezone.utc)
        for uid in range(7001, 7001 + USERS):
            stmt = sqlite_insert(UserPreference).values(
                user_id=uid,
                favorite_team_id=1610612738,
                tz_offset_hours=5,
                updated_at=now,
            ).on_conflict_do_nothing()
            await session.execute(stmt)

    await writer.submit(_bulk_insert, wait=True)

    async with mem_session_maker() as session:
        result = await session.execute(select(UserPreference))
        rows = result.scalars().all()

    assert len(rows) == USERS
    assert all(r.tz_offset_hours == 5 for r in rows)


# ---------------------------------------------------------------------------
# Test 7 — error isolation: one bad callback must not block subsequent jobs
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_error_does_not_block_subsequent_jobs(writer, mem_session_maker):
    """A failing callback must not prevent subsequent jobs from committing."""

    async def _bad_callback(session: AsyncSession) -> None:
        raise RuntimeError("Intentional test failure")

    async def _good_callback(session: AsyncSession) -> None:
        stmt = sqlite_insert(UserPreference).values(
            user_id=8888,
            favorite_team_id=1610612738,
            tz_offset_hours=3,
            updated_at=datetime.now(timezone.utc),
        ).on_conflict_do_nothing()
        await session.execute(stmt)

    # Bad job — wait=True so we catch the exception
    with pytest.raises(RuntimeError, match="Intentional test failure"):
        await writer.submit(_bad_callback, wait=True)

    # Good job queued right after must still succeed
    await writer.submit(_good_callback, wait=True)

    async with mem_session_maker() as session:
        result = await session.execute(
            select(UserPreference).where(UserPreference.user_id == 8888)
        )
        row = result.scalar_one_or_none()

    assert row is not None, "Good job after bad job must still commit"
    assert row.favorite_team_id == 1610612738
