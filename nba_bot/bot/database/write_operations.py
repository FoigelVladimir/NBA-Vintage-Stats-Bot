"""Route production mutations through the writer while preserving isolated sessions."""

from collections.abc import Awaitable, Callable, Sequence

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Executable


async def write_transaction(
    session: AsyncSession,
    callback: Callable[[AsyncSession], Awaitable[None]],
    *,
    wait: bool = True,
) -> None:
    """Commit a mutation in the production queue or the caller's offline/test DB."""
    if session.info.get("writer_transaction"):
        # Nested repository mutations belong to the queued job's transaction.
        # Only the writer commits or rolls back the complete job.
        await callback(session)
        return
    from bot.database.session import db_writer

    if session.info.get("use_database_writer"):
        if not db_writer.has_started:
            raise RuntimeError("production writer is not running")
        await db_writer.submit(callback, wait=wait)
        # Reads must not keep ORM values from before the separate writer commit.
        session.expire_all()
        return
    try:
        await callback(session)
        await session.commit()
    except BaseException:
        await session.rollback()
        raise


async def write_statements(
    session: AsyncSession, statements: Sequence[Executable]
) -> None:
    """Commit a sequence of SQL statements atomically."""
    if not statements:
        return

    async def operation(write_session: AsyncSession) -> None:
        for statement in statements:
            await write_session.execute(statement)

    await write_transaction(session, operation)
