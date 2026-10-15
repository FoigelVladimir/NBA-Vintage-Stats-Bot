"""Bounded reusable SQLite leases for synchronous logical archive reads."""
import sqlite3
from pathlib import Path
from threading import Event, Lock
from weakref import WeakKeyDictionary

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.pool import QueuePool, PoolProxiedConnection, ConnectionPoolEntry

_gate = Lock()
_pools: WeakKeyDictionary[Engine, tuple[Engine, Event]] = WeakKeyDictionary()


def _dispose(owner: Engine) -> None:
    with _gate:
        entry = _pools.pop(owner, None)
        if entry is not None:
            pool, retired = entry
            retired.set()
    if entry is not None:
        pool.dispose()


def open_archive_reader(owner: Engine, path: Path) -> PoolProxiedConnection:
    configured = Path(owner.url.database) if owner.url.database is not None else None
    if configured is None or (configured != path and configured.resolve() != path.resolve()):
        raise ValueError("Archive pool must belong to the configured database")
    with _gate:
        entry = _pools.get(owner)
        if entry is None:
            uri = path.resolve().as_uri() + "?mode=ro"

            def connect() -> sqlite3.Connection:
                # A lease belongs exclusively to one calling thread at a time.
                connection = sqlite3.connect(uri, uri=True, timeout=5,
                                             check_same_thread=False, isolation_level=None)
                connection.row_factory = sqlite3.Row
                return connection

            pool = create_engine("sqlite://", creator=connect, poolclass=QueuePool,
                                 pool_size=8, max_overflow=0, pool_timeout=5,
                                 pool_reset_on_return="rollback")
            retired = Event()

            @event.listens_for(pool, "checkin")
            def close_retired(connection: sqlite3.Connection | None, record: ConnectionPoolEntry) -> None:
                if retired.is_set():
                    record.invalidate()

            entry = pool, retired
            _pools[owner] = entry
            if not event.contains(owner, "engine_disposed", _dispose):
                event.listen(owner, "engine_disposed", _dispose)
        # Disposal cannot retire this pool between choosing it and checkout.
        # Returning a lease does not need this lock, so a saturated pool can
        # still make progress while checkout waits for a free connection.
        return entry[0].raw_connection()
