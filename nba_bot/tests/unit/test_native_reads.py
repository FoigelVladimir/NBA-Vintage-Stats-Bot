import asyncio
from contextvars import ContextVar
from pathlib import Path
from threading import Event

import pytest
import pytest_asyncio
from sqlalchemy import ForeignKey, JSON, event, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, joinedload, mapped_column, object_session, relationship

from bot.config import config
from bot.database.native_reads import (NativeReader, activate_native_reads, native_read_metrics,
                                       native_reader, shutdown_native_reads)
from bot.database.read_session import ShortReadSession
from bot.database.shared_repository_reads import share_repository_read


class FactsBase(DeclarativeBase):
    pass


class Fact(FactsBase):
    __tablename__ = 'native_test_facts'
    id: Mapped[int] = mapped_column(primary_key=True)
    value: Mapped[int]
    payload: Mapped[dict] = mapped_column(JSON)
    children: Mapped[list['Child']] = relationship()


class Child(FactsBase):
    __tablename__ = 'native_test_children'
    id: Mapped[int] = mapped_column(primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey('native_test_facts.id'))


class FactRepository:
    def __init__(self, session):
        self.session = session

    @share_repository_read
    async def value(self):
        assert not self.session.info.get('use_database_writer')
        return await self.session.scalar(select(Fact))


@pytest_asyncio.fixture
async def database(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'native_read_workers', 2)
    engine = create_async_engine('sqlite+aiosqlite:///' + (tmp_path / 'facts.sqlite').as_posix())
    async with engine.begin() as connection:
        await connection.run_sync(FactsBase.metadata.create_all)
    writer = async_sessionmaker(engine, expire_on_commit=False)
    async with writer() as session:
        session.add(Fact(id=1, value=10, payload={'items': [1, 2]}, children=[Child(id=1)]))
        await session.commit()
    activate_native_reads(engine)
    try:
        yield engine, writer
    finally:
        await shutdown_native_reads(engine)
        await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize('method', ['execute', 'scalars', 'scalar', 'get'])
async def test_buffered_detached_reads_keep_json_and_see_writer_commits(database, method):
    engine, writer = database
    async with ShortReadSession(bind=engine) as reader:
        if method == 'get':
            row = await reader.get(Fact, 1)
        else:
            result = await getattr(reader, method)(select(Fact))
            row = result.scalar_one() if method == 'execute' else result.one() if method == 'scalars' else result
        assert row.value == 10 and row.payload == {'items': [1, 2]}
        assert object_session(row) is None and not reader.in_transaction()
        row.payload['items'].append(99)
        async with writer() as session:
            stored = await session.get(Fact, 1)
            stored.value = 20
            await session.commit()
        again = await reader.get(Fact, 1)
        assert again.value == 20 and again.payload == {'items': [1, 2]}
        assert native_read_metrics(engine)['native_read_workers'] == 2


@pytest.mark.asyncio
@pytest.mark.parametrize('opt_out', [False, True])
async def test_owned_repository_reads_preserve_backend_choice_without_writer_permission(database, opt_out):
    engine, _ = database
    async with ShortReadSession(bind=engine, info={'native_reads': not opt_out}) as reader:
        first, second = await asyncio.gather(FactRepository(reader).value(), FactRepository(reader).value())
        first.payload['items'].append(99)
        assert second.payload == {'items': [1, 2]}
        assert native_read_metrics(engine)['native_read_workers'] == (0 if opt_out else 2)


@pytest.mark.asyncio
async def test_joined_eager_loader_retains_async_unique_contract(database):
    engine, _ = database
    async with ShortReadSession(bind=engine) as reader:
        result = await reader.execute(select(Fact).options(joinedload(Fact.children)))
        row = result.unique().scalar_one()
        assert len(row.children) == 1 and object_session(row) is None
        assert native_read_metrics(engine)['native_read_workers'] == 0


@pytest.mark.asyncio
async def test_shutdown_does_not_recreate_native_pool_until_explicit_startup(database):
    engine, _ = database
    async with ShortReadSession(bind=engine) as reader:
        assert (await reader.get(Fact, 1)).value == 10
        before = native_reader(engine, 'get', (Fact, 1), {})
        await shutdown_native_reads(engine)
        assert (await reader.get(Fact, 1)).value == 10  # Original async fallback.
        assert native_read_metrics(engine)['native_read_workers'] == 0
        activate_native_reads(engine)
        assert (await reader.get(Fact, 1)).value == 10
        assert native_reader(engine, 'get', (Fact, 1), {}) is not before


@pytest.mark.asyncio
async def test_native_connection_is_readonly_even_without_facade_guard(database):
    engine, _ = database
    backend = native_reader(engine, 'execute', (select(Fact),), {})
    with pytest.raises(OperationalError, match='readonly'):
        await backend.read('execute', text('UPDATE native_test_facts SET value=99'))
    async with ShortReadSession(bind=engine) as reader:
        assert (await reader.get(Fact, 1)).value == 10


@pytest.mark.asyncio
async def test_cancelled_waiter_keeps_admission_until_real_thread_finishes(database):
    engine, _ = database
    backend = NativeReader(Path(engine.url.database), workers=1, capacity=1)
    entered, release = Event(), Event()

    def hold():
        entered.set()
        assert release.wait(5)
        return 1

    @event.listens_for(backend.engine, 'connect')
    def register(connection, record):
        connection.create_function('hold', 0, hold)

    first = asyncio.create_task(backend.read('scalar', text('SELECT hold()')))
    second = None
    try:
        assert await asyncio.to_thread(entered.wait, 2)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        second = asyncio.create_task(backend.read('scalar', text('SELECT 2')))
        for _ in range(20):
            if backend.waiting:
                break
            await asyncio.sleep(0)
        metrics = backend.metrics()
        assert metrics['native_read_active'] == 1
        assert metrics['native_read_queued'] == 0 and metrics['native_read_waiting'] == 1
        release.set()
        assert await asyncio.wait_for(second, 2) == 2
    finally:
        release.set()
        await asyncio.gather(first, *([second] if second is not None else []), return_exceptions=True)
        await backend.close()
    assert backend.engine.pool.checkedout() == 0
    with pytest.raises(RuntimeError, match='closed'):
        await backend.read('scalar', text('SELECT 3'))


@pytest.mark.asyncio
async def test_worker_context_does_not_leak_between_requests(database):
    engine, _ = database
    context = ContextVar('native-test', default=0)
    backend = native_reader(engine, 'scalar', (text('SELECT test_context()'),), {})

    @event.listens_for(backend.engine, 'connect')
    def register(connection, record):
        connection.create_function('test_context', 0, context.get)

    for value in (7, 11):
        token = context.set(value)
        try:
            assert await backend.read('scalar', text('SELECT test_context()')) == value
            assert context.get() == value
        finally:
            context.reset(token)
