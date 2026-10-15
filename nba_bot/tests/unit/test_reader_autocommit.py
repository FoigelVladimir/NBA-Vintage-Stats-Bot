import pytest
from sqlalchemy import select
from sqlalchemy.dialects.sqlite.aiosqlite import AsyncAdapt_aiosqlite_connection
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.database.base import Base
from bot.database.models import Team
from bot.database.read_session import ShortReadSession
from bot.database.session import _reader_engine_options


@pytest.mark.asyncio
@pytest.mark.parametrize("in_memory", [False, True])
async def test_read_rollback_overhead_and_writer_atomicity(tmp_path, monkeypatch, in_memory):
    url = ("sqlite+aiosqlite:///:memory:" if in_memory else
           "sqlite+aiosqlite:///" + (tmp_path / "roles.sqlite").as_posix())
    reader_engine = create_async_engine(url, **_reader_engine_options(url))
    writer_engine = reader_engine if in_memory else create_async_engine(url, pool_size=1, max_overflow=0)
    readers = async_sessionmaker(reader_engine, class_=ShortReadSession)
    writers = async_sessionmaker(writer_engine, expire_on_commit=False)
    try:
        async with writer_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            await connection.execute(Team.__table__.insert().values(
                id=1, full_name="Team", abbreviation="TST", conference="East", division="Atlantic"))
        # Exclude one-time dialect initialization from the per-query counter.
        async with readers() as reader:
            assert await reader.scalar(select(Team.id)) == 1

        rollbacks = []
        original = AsyncAdapt_aiosqlite_connection.rollback

        def counted(connection):
            rollbacks.append(connection.isolation_level)
            return original(connection)

        monkeypatch.setattr(AsyncAdapt_aiosqlite_connection, "rollback", counted)
        async with readers() as reader:
            for _ in range(5):
                assert (await reader.get(Team, 1)).full_name == "Team"
                assert await reader.scalar(select(Team.id)) == 1
        if in_memory:
            assert rollbacks and all(level is not None for level in rollbacks)
        else:
            assert rollbacks == []  # Physical DBAPI calls after initialization.
        rollbacks.clear()

        with pytest.raises(RuntimeError, match="fail write"):
            async with writers() as writer:
                async with writer.begin():
                    writer.add(Team(id=2, full_name="Partial", abbreviation="PRT",
                                    conference="East", division="Atlantic"))
                    await writer.flush()
                    raise RuntimeError("fail write")
        assert rollbacks and all(level is not None for level in rollbacks)
        async with readers() as reader:
            assert await reader.get(Team, 2) is None
            assert (await reader.get(Team, 1)).full_name == "Team"
        if not in_memory:
            assert reader_engine.pool.checkedout() == 0
    finally:
        await reader_engine.dispose()
        if writer_engine is not reader_engine:
            await writer_engine.dispose()
