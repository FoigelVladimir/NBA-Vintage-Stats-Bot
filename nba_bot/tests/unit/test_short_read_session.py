"""Regressions for nested screen reads with a deliberately one-slot pool."""

import asyncio

import pytest
from sqlalchemy import inspect, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from bot.database.base import Base
from bot.database.models import Team
from bot.database.read_session import ShortReadSession
from bot.middlewares.db import DatabaseSessionMiddleware


@pytest.mark.asyncio
async def test_nested_screen_reads_release_one_slot_and_preserve_loaded_rows(tmp_path):
    engine = create_async_engine(
        "sqlite+aiosqlite:///" + (tmp_path / "read.sqlite").as_posix(),
        pool_size=1, max_overflow=0, pool_timeout=.2,
    )
    factory = async_sessionmaker(engine, class_=ShortReadSession, expire_on_commit=False)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            await connection.execute(Team.__table__.insert().values(
                id=1, full_name="Team", abbreviation="TST", conference="East", division="Atlantic"))

        async def handler(event, data):
            outer = await data["team_repo"].get_by_id(1)
            assert inspect(outer).detached
            async with factory() as inner:
                other = await inner.get(Team, 1)
                rows = (await inner.scalars(select(Team))).all()
                result = await inner.execute(select(Team))
                assert result.scalar_one().full_name == "Team"
                assert rows[0].full_name == other.full_name == outer.full_name
                outer.full_name = "accidental edit"
            return outer.abbreviation

        middleware = DatabaseSessionMiddleware(factory)
        assert await middleware(handler, object(), {}) == "TST"
        assert engine.pool.checkedout() == 0
        values = await asyncio.wait_for(asyncio.gather(*(
            middleware(handler, object(), {}) for _ in range(20))), 10)
        assert engine.pool.checkedout() == 0
        assert values == ["TST"] * 20
        async with factory() as reader:
            assert await reader.scalar(text("SELECT count(*) FROM teams")) == 1
            assert (await reader.get(Team, 1)).full_name == "Team"
            with pytest.raises(ValueError, match="SELECT only"):
                await reader.execute(update(Team).values(full_name="wrong"))
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_cancellation_returns_connection(tmp_path):
    engine = create_async_engine(
        "sqlite+aiosqlite:///" + (tmp_path / "cancel.sqlite").as_posix(),
        pool_size=1, max_overflow=0,
    )
    # This regression deliberately exhausts the async pool, not the native pool.
    factory = async_sessionmaker(engine, class_=ShortReadSession, info={'native_reads': False})
    try:
        async with engine.connect():
            async with factory() as reader:
                pending = asyncio.create_task(reader.scalar(select(1)))
                await asyncio.sleep(.02)
                pending.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await pending
        async with factory() as reader:
            assert await reader.scalar(select(1)) == 1
        assert engine.pool.checkedout() == 0
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_empty_facade_cleanup_avoids_tasks_but_explicit_lease_uses_async_cleanup(tmp_path, monkeypatch):
    engine = create_async_engine('sqlite+aiosqlite:///' + (tmp_path / 'cleanup.sqlite').as_posix(),
                                 pool_size=1, max_overflow=0)
    calls = []
    original = AsyncSession.close
    async def counted(self):
        calls.append(self)
        await original(self)
    monkeypatch.setattr(AsyncSession, 'close', counted)
    try:
        async with ShortReadSession(bind=engine) as reader:
            await reader.rollback()
            await reader.close()
        assert not calls
        async with ShortReadSession(bind=engine) as reader:
            await reader.connection()
            assert reader.in_transaction() and engine.pool.checkedout() == 1
        assert calls == [reader] and engine.pool.checkedout() == 0

        class Custom(ShortReadSession):
            pass
        async with Custom(bind=engine) as custom:
            pass
        assert calls == [reader, custom]
    finally:
        await engine.dispose()
