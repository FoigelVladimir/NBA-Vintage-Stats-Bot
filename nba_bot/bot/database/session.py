from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from bot.config import config, BASE_DIR
from bot.database.base import Base
from bot.database.writer import AsyncDatabaseWriter

def get_engine_url(url: str) -> str:
    """Normalize SQLite URL to absolute path if relative."""
    if url.startswith("sqlite+aiosqlite:///") and not (url.startswith("sqlite+aiosqlite:////") or ":" in url[19:22]):
        filename = url.replace("sqlite+aiosqlite:///", "")
        db_file = BASE_DIR / filename
        return f"sqlite+aiosqlite:///{db_file.as_posix()}"
    return url

engine = create_async_engine(
    get_engine_url(config.database_url),
    echo=False,
    future=True
)

@event.listens_for(engine.sync_engine, "connect")
def configure_sqlite_pragmas(dbapi_connection, connection_record):
    """Configure high-concurrency SQLite pragmas (WAL mode, busy timeout, memory cache)."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA synchronous=NORMAL;")
    cursor.execute("PRAGMA busy_timeout=10000;")     # Ожидание 10с при параллельных транзакциях
    cursor.execute("PRAGMA cache_size=-64000;")      # 64 МБ кэша страниц в RAM
    cursor.execute("PRAGMA temp_store=MEMORY;")
    cursor.close()

async_session_maker = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False
)

# ---------------------------------------------------------------------------
# Dedicated write engine & session factory (single connection for SWMR)
# ---------------------------------------------------------------------------
# pool_size=1 + max_overflow=0 guarantees exactly one connection is used for
# all writes, eliminating SQLite WAL writer contention.
write_engine = create_async_engine(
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
    """Create all database tables and ensure backward-compatible column migrations."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        def _migrate_columns(sync_conn):
            try:
                res = sync_conn.exec_driver_sql("PRAGMA table_info(players);").fetchall()
                existing_cols = {row[1] for row in res}
                new_columns = [
                    ("position", "TEXT"),
                    ("jersey", "TEXT"),
                    ("height", "TEXT"),
                    ("weight", "TEXT"),
                    ("draft_info", "TEXT"),
                    ("college", "TEXT"),
                    ("pts_career", "REAL"),
                    ("reb_career", "REAL"),
                    ("ast_career", "REAL"),
                    ("gp_career", "INTEGER"),
                    ("fg_pct", "REAL"),
                    ("fg3_pct", "REAL"),
                    ("ft_pct", "REAL"),
                    ("career_payload", "JSON"),
                ]
                for col_name, col_type in new_columns:
                    if col_name not in existing_cols:
                        try:
                            sync_conn.exec_driver_sql(f"ALTER TABLE players ADD COLUMN {col_name} {col_type};")
                        except Exception:
                            pass

                # Migrate historical_standings columns if missing
                res_stnd = sync_conn.exec_driver_sql("PRAGMA table_info(historical_standings);").fetchall()
                existing_stnd_cols = {row[1] for row in res_stnd}
                for col_name, col_type in [("points_pg", "REAL"), ("opp_points_pg", "REAL")]:
                    if col_name not in existing_stnd_cols:
                        try:
                            sync_conn.exec_driver_sql(f"ALTER TABLE historical_standings ADD COLUMN {col_name} {col_type};")
                        except Exception:
                            pass
            except Exception:
                pass

        await conn.run_sync(_migrate_columns)
