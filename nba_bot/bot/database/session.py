from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlencode
from sqlalchemy import event
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from bot.config import config, BASE_DIR
from bot.database.base import Base
from bot.database.writer import AsyncDatabaseWriter
from bot.database.read_session import ShortReadSession

def get_engine_url(url: str) -> str:
    """Normalize SQLite URL to absolute path if relative."""
    parsed = make_url(url)
    if parsed.get_backend_name() == "sqlite" and parsed.database not in (None, "", ":memory:"):
        db_file = Path(parsed.database)
        if not db_file.is_absolute():
            db_file = BASE_DIR / db_file
        # SQLite treats its database component as a filename. URL.render_as_string
        # escapes the Windows drive colon to %3A, which becomes a different path.
        query = "?" + urlencode(dict(parsed.query), doseq=True) if parsed.query else ""
        return f"{parsed.drivername}:///{db_file.as_posix()}{query}"
    return url

_reader_url = get_engine_url(config.database_url)
# Keep the same maximum of 15 readers, but reuse all of them. QueuePool's
# default 5 + 10 overflow closes the extra connections on return; aiosqlite
# would recreate threads and SQLite page caches on subsequent short queries.
def _reader_engine_options(url: str) -> dict:
    if make_url(url).database in (None, "", ":memory:"):
        # In-memory databases share this engine with the transactional writer.
        return {}
    return {
        "pool_size": 15, "max_overflow": 0,
        # Each facade read is already independent. Avoid a no-op DBAPI rollback
        # and its aiosqlite worker round trip after every buffered SELECT.
        "isolation_level": "AUTOCOMMIT", "skip_autocommit_rollback": True,
    }


_reader_pool_options = _reader_engine_options(_reader_url)
engine = create_async_engine(
    _reader_url,
    echo=False,
    future=True,
    **_reader_pool_options,
)


def get_database_file_path() -> Path | None:
    """Return the one configured application database file, or None for memory DBs."""
    database = engine.url.database
    if database in (None, "", ":memory:"):
        return None
    return Path(database)

@event.listens_for(engine.sync_engine, "connect")
def configure_sqlite_pragmas(dbapi_connection, connection_record):
    """Configure high-concurrency SQLite pragmas (WAL mode, busy timeout, memory cache)."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.execute("PRAGMA synchronous=NORMAL;")
    cursor.execute("PRAGMA busy_timeout=10000;")     # Ожидание 10с при параллельных транзакциях
    cursor.execute("PRAGMA cache_size=-64000;")      # 64 МБ кэша страниц в RAM
    cursor.execute("PRAGMA temp_store=MEMORY;")
    cursor.close()

async_session_maker = async_sessionmaker(
    bind=engine,
    info={"use_database_writer": True},
    class_=ShortReadSession,
    expire_on_commit=False,
    autoflush=False
)

# ---------------------------------------------------------------------------
# Dedicated write engine & session factory (single connection for SWMR)
# ---------------------------------------------------------------------------
# pool_size=1 + max_overflow=0 guarantees exactly one connection is used for
# all writes, eliminating SQLite WAL writer contention.
write_engine = engine if engine.url.database in (None, "", ":memory:") else create_async_engine(
    get_engine_url(config.database_url),
    echo=False,
    future=True,
    pool_size=1,
    max_overflow=0,
)

@event.listens_for(write_engine.sync_engine, "connect")
def configure_write_pragmas(dbapi_connection, connection_record):
    """Apply WAL pragmas to the dedicated write connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.execute("PRAGMA synchronous=NORMAL;")
    cursor.execute("PRAGMA busy_timeout=10000;")
    cursor.execute("PRAGMA cache_size=-64000;")
    cursor.execute("PRAGMA temp_store=MEMORY;")
    cursor.close()

write_session_maker = async_sessionmaker(
    bind=write_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)

# Module-level singleton — start() / stop() called from aiogram lifecycle hooks
db_writer = AsyncDatabaseWriter(write_session_maker, maxsize=5_000)

@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Async session context manager."""
    async with async_session_maker() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

async def init_db():
    """Single write connection, explicit ordered schema versions and integrity checks."""
    async with write_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        from bot.database.schema_migrations import migrate_versioned
        await conn.run_sync(migrate_versioned)
        from bot.database.history_read_indexes import ensure_history_read_indexes
        await conn.run_sync(ensure_history_read_indexes)
        from bot.database.season_benchmark_generations import ensure_benchmark_generations
        await conn.run_sync(ensure_benchmark_generations)
