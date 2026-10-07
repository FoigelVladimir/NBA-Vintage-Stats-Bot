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

engine = create_async_engine(
    get_engine_url(config.database_url),
    echo=False,
    future=True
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
            # Fail visibly if a migration cannot be applied; never report a broken schema as ready.
            migrations = {
                "players": [
                    ("position", "TEXT"), ("jersey", "TEXT"), ("height", "TEXT"),
                    ("weight", "TEXT"), ("draft_info", "TEXT"), ("college", "TEXT"),
                    ("pts_career", "REAL"), ("reb_career", "REAL"), ("ast_career", "REAL"),
                    ("gp_career", "INTEGER"), ("fg_pct", "REAL"), ("fg3_pct", "REAL"),
                    ("ft_pct", "REAL"), ("career_payload", "JSON"),
                ],
                "historical_standings": [("points_pg", "REAL"), ("opp_points_pg", "REAL")],
            }
            for table, columns in migrations.items():
                existing = {
                    row[1] for row in sync_conn.exec_driver_sql(f"PRAGMA table_info({table});")
                }
                for name, column_type in columns:
                    if name not in existing:
                        sync_conn.exec_driver_sql(
                            f"ALTER TABLE {table} ADD COLUMN {name} {column_type};"
                        )

        await conn.run_sync(_migrate_columns)
        from bot.database.schema_migrations import migrate_unknown_values
        await conn.run_sync(lambda sync_conn: migrate_unknown_values(sync_conn.exec_driver_sql))
