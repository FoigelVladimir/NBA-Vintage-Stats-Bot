"""Bounded native SQLite reads; mutations remain in the async database writer."""
import asyncio
import sqlite3
from concurrent.futures import Future, ThreadPoolExecutor
from contextvars import copy_context
from pathlib import Path
from threading import Event, Lock
from weakref import WeakKeyDictionary, WeakSet, finalize

from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.orm import Session
from sqlalchemy.pool import QueuePool


class NativeReader:
    """One buffered SELECT per work item, with no lease held by its caller."""

    def __init__(self, path: Path, *, workers: int, capacity: int = 64):
        if not 1 <= workers <= 8 or capacity < workers:
            raise ValueError('invalid native reader bounds')
        self.loop = asyncio.get_running_loop()
        self.workers = workers
        self.capacity = capacity
        self.waiting = 0
        self._slots = asyncio.Semaphore(capacity)
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix='sqlite-read')
        self._jobs: set[Future] = set()
        self._lock = Lock()
        self._retired = Event()
        self._finalizer = None
        uri = path.resolve().as_uri() + '?mode=ro'

        def connect():
            connection = sqlite3.connect(uri, uri=True, check_same_thread=False,
                                         isolation_level=None, timeout=5)
            connection.execute('PRAGMA foreign_keys=ON')
            connection.execute('PRAGMA cache_size=-64000')
            connection.execute('PRAGMA temp_store=MEMORY')
            return connection

        self.engine = create_engine('sqlite://', creator=connect, poolclass=QueuePool,
            pool_size=workers, max_overflow=0, pool_timeout=5,
            isolation_level='AUTOCOMMIT', skip_autocommit_rollback=True)
        retired = self._retired

        @event.listens_for(self.engine, 'checkin')
        def close_retired(connection, record):
            if retired.is_set():
                record.invalidate()

    def _finished(self, future):
        with self._lock:
            self._jobs.discard(future)
        # A cancelled waiter does not release admission while its thread runs.
        if not self.loop.is_closed():
            try:
                self.loop.call_soon_threadsafe(self._slots.release)
            except RuntimeError:
                if not self.loop.is_closed():
                    raise

    async def read(self, method, *args, **kwargs):
        if asyncio.get_running_loop() is not self.loop:
            raise RuntimeError('native reader belongs to another event loop')
        self.waiting += 1
        try:
            await self._slots.acquire()
        finally:
            self.waiting -= 1
        if self._retired.is_set():
            self._slots.release()
            raise RuntimeError('native reader is closed')

        def work():
            with Session(self.engine, autoflush=False, expire_on_commit=False) as session:
                if method in ('execute', 'scalars'):
                    result = session.execute(*args, **kwargs).freeze()()
                    return result.scalars() if method == 'scalars' else result
                return getattr(session, method)(*args, **kwargs)

        try:
            future = self._executor.submit(copy_context().run, work)
        except BaseException:
            self._slots.release()
            raise
        with self._lock:
            self._jobs.add(future)
        future.add_done_callback(self._finished)
        return await asyncio.wrap_future(future)

    def metrics(self):
        with self._lock:
            active = sum(job.running() for job in self._jobs)
            queued = sum(not job.running() and not job.done() for job in self._jobs)
        return {'native_read_workers': self.workers, 'native_read_active': active,
                'native_read_queued': queued, 'native_read_waiting': self.waiting,
                'native_read_admission': self.capacity}

    def retire(self):
        """Synchronous engine disposal must not block the event loop on a read."""
        self._retired.set()
        if self._finalizer is not None:
            self._finalizer.detach()
        self._executor.shutdown(wait=False, cancel_futures=True)
        self.engine.dispose()

    async def close(self):
        self._retired.set()
        with self._lock:
            jobs = tuple(self._jobs)
        if jobs:
            await asyncio.gather(*(asyncio.wrap_future(job) for job in jobs), return_exceptions=True)
        # All work has finished; joining idle threads cannot wait on database IO.
        self.retire()
        self._executor.shutdown(wait=True, cancel_futures=True)


_gate = Lock()
_readers = WeakKeyDictionary()
_disabled = WeakSet()


def _disposed(owner):
    with _gate:
        reader = _readers.pop(owner, None)
        _disabled.add(owner)
    if reader is not None:
        reader.retire()


def activate_native_reads(owner):
    """Explicit application startup permits a new reader after shutdown."""
    if not isinstance(owner, AsyncEngine):
        return
    with _gate:
        _disabled.discard(owner.sync_engine)


async def shutdown_native_reads(owner):
    if not isinstance(owner, AsyncEngine):
        return
    with _gate:
        _disabled.add(owner.sync_engine)
        reader = _readers.pop(owner.sync_engine, None)
    if reader is not None:
        await reader.close()


def native_reader(owner, method, args, kwargs):
    from bot.config import config

    if not config.native_read_workers or not isinstance(owner, AsyncEngine):
        return None
    url = owner.url
    if (owner.dialect.name != 'sqlite' or url.database in (None, '', ':memory:')
            or ':memory:' in url.database or url.query.get('mode') == 'memory'
            or url.query.get('uri')):
        return None
    # Eager loaders and streaming retain the original SQLAlchemy async contract,
    # including joined-load unique() requirements. Ordinary buffered reads use
    # the native backend independently of whether their facade can enqueue writes.
    if kwargs.get('options'):
        return None
    statement = args[0] if args else None
    if method != 'get' and statement is not None:
        if getattr(statement, '_with_options', ()):
            return None
        options = statement.get_execution_options()
        if options.get('stream_results') or (kwargs.get('execution_options') or {}).get('stream_results'):
            return None
    key = owner.sync_engine
    with _gate:
        if key in _disabled:
            return None
        reader = _readers.get(key)
        if reader is None:
            reader = NativeReader(Path(url.database), workers=config.native_read_workers)
            reader._finalizer = finalize(key, reader.retire)
            _readers[key] = reader
            if not event.contains(key, 'engine_disposed', _disposed):
                event.listen(key, 'engine_disposed', _disposed)
        if reader.loop is not asyncio.get_running_loop():
            return None
        return reader


def native_read_metrics(owner):
    with _gate:
        reader = _readers.get(owner.sync_engine) if isinstance(owner, AsyncEngine) else None
    if reader is None:
        return {'native_read_workers': 0, 'native_read_active': 0,
                'native_read_queued': 0, 'native_read_waiting': 0, 'native_read_admission': 0}
    return reader.metrics()
