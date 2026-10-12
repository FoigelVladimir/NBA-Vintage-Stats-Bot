"""
bot/database/writer.py
======================
Single-writer queue for SQLite WAL mode.

Problem
-------
SQLite WAL allows many concurrent *readers* but only one *writer* at a time.
When 5 000+ users trigger handlers simultaneously alongside the LiveDaemon
background task, multiple coroutines race to write and the losers receive
``OperationalError: database is locked`` — even with ``busy_timeout=10000``.

Solution
--------
``AsyncDatabaseWriter`` serialises *all* writes through a single
``asyncio.Queue`` processed by one long-lived background task. Each job owns
a fresh ``AsyncSession`` and one transaction; the write engine still has one
connection. ORM and transaction state cannot leak between jobs.

Usage
-----
Fire-and-forget (no result needed)::

    await db_writer.execute(my_stmt)

Awaitable (caller waits for commit)::

    await db_writer.execute(my_stmt, wait=True)

Batch (multiple statements in one transaction)::

    await db_writer.execute_many([stmt1, stmt2, stmt3], wait=True)

Custom coroutine callback::

    async def _my_op(session: AsyncSession) -> None:
        session.add(MyModel(...))

    await db_writer.submit(_my_op, wait=True)
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Internal job type
# ---------------------------------------------------------------------------

_Callback = Callable[[AsyncSession], Awaitable[None]]


@dataclass
class _WriteJob:
    """A unit of work placed on the writer queue."""

    callback: _Callback
    future: Optional[asyncio.Future] = field(default=None, compare=False)
    enqueued_at: float = field(default_factory=time.monotonic, compare=False)


# ---------------------------------------------------------------------------
# Main class
# ---------------------------------------------------------------------------


class AsyncDatabaseWriter:
    """Serialise all SQLite writes through a single background worker.

    Parameters
    ----------
    session_maker:
        A ``async_sessionmaker`` bound to the write engine.
    maxsize:
        Maximum pending jobs.  Back-pressure is applied to callers once the
        queue is full (``put`` will block until space is available).
    """

    def __init__(
        self,
        session_maker: async_sessionmaker,
        *,
        maxsize: int = 5_000,
    ) -> None:
        self._session_maker = session_maker
        self._queue: asyncio.Queue[_WriteJob] = asyncio.Queue(maxsize=maxsize)
        self._worker_task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()
        self._submitting = 0
        self.last_wait_seconds = 0.0
        self.last_transaction_seconds = 0.0
        self.completed_jobs = 0

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    @property
    def is_running(self) -> bool:
        """Return True if the background worker task is active and not finished."""
        return self._worker_task is not None and not self._worker_task.done()

    @property
    def has_started(self) -> bool:
        """Distinguish an offline process from a stopped or failed production worker."""
        return self._worker_task is not None

    def start(self) -> None:
        """Spawn the background worker task.

        Call once during application startup (e.g. in the ``on_startup``
        hook of your aiogram dispatcher).
        """
        if self._worker_task is not None and not self._worker_task.done():
            log.warning("AsyncDatabaseWriter already running — start() ignored")
            return
        self._stop_event.clear()
        loop = asyncio.get_running_loop()
        self._worker_task = loop.create_task(
            self._worker_loop(), name="db-writer-worker"
        )
        log.info(
            "AsyncDatabaseWriter started (queue maxsize=%d)", self._queue.maxsize
        )

    async def stop(self, *, timeout: float = 30.0) -> None:
        """Gracefully drain the queue and stop the worker.

        Parameters
        ----------
        timeout:
            Seconds to wait for the queue to drain before forcibly
            cancelling the worker task.
        """
        log.info("AsyncDatabaseWriter stopping — draining queue …")
        self._stop_event.set()

        if self._worker_task is None or self._worker_task.cancelled():
            return

        try:
            await asyncio.wait_for(asyncio.shield(self._worker_task), timeout=timeout)
        except asyncio.TimeoutError:
            log.warning(
                "AsyncDatabaseWriter drain timed out after %.0fs — cancelling",
                timeout,
            )
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        except asyncio.CancelledError:
            # A cancelled shutdown must not leave the shielded worker using
            # sessions that the application is about to dispose.
            self._worker_task.cancel()
            await asyncio.gather(self._worker_task, return_exceptions=True)
            raise

        log.info("AsyncDatabaseWriter stopped")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def execute(
        self,
        stmt,
        *,
        wait: bool = False,
    ) -> Optional[asyncio.Future]:
        """Enqueue a single SQLAlchemy statement.

        Parameters
        ----------
        stmt:
            Any executable SQLAlchemy construct (``Insert``, ``Update``,
            ``Delete``, etc.).
        wait:
            If ``True`` the coroutine suspends until the statement is
            committed (or raises on error).  If ``False`` returns
            immediately (fire-and-forget).

        Returns
        -------
        asyncio.Future | None
            The future (already resolved) when ``wait=True``, else ``None``.
        """

        async def _cb(session: AsyncSession) -> None:
            await session.execute(stmt)

        return await self.submit(_cb, wait=wait)

    async def execute_many(
        self,
        stmts: list,
        *,
        wait: bool = False,
    ) -> Optional[asyncio.Future]:
        """Enqueue multiple statements as a single atomic transaction.

        Parameters
        ----------
        stmts:
            Ordered list of SQLAlchemy executables.
        wait:
            Same semantics as :meth:`execute`.
        """

        async def _cb(session: AsyncSession) -> None:
            for s in stmts:
                await session.execute(s)

        return await self.submit(_cb, wait=wait)

    async def submit(
        self,
        callback: _Callback,
        *,
        wait: bool = False,
    ) -> Optional[asyncio.Future]:
        """Enqueue an arbitrary async callback that receives the write session.

        The callback **must not** call ``session.commit()`` or
        ``session.rollback()`` — the worker manages the transaction
        boundary.

        Parameters
        ----------
        callback:
            ``async def my_op(session: AsyncSession) -> None: ...``
        wait:
            Suspend until the callback has been committed (or failed).
        """
        if not self.is_running or self._stop_event.is_set():
            raise RuntimeError("Database writer is not accepting writes")

        loop = asyncio.get_running_loop()
        future: Optional[asyncio.Future] = loop.create_future() if wait else None
        job = _WriteJob(callback=callback, future=future)
        put_task = loop.create_task(self._queue.put(job))
        self._submitting += 1
        try:
            done, _ = await asyncio.wait(
                (put_task, self._worker_task), return_when=asyncio.FIRST_COMPLETED
            )
            if put_task not in done:
                raise RuntimeError("Database writer stopped before accepting the write")
            await put_task
            if self._worker_task.done():
                self._fail_pending_jobs()
                if future is None:
                    raise RuntimeError("Database writer stopped before committing the write")
            if wait and future is not None:
                await asyncio.wait(
                    (future, self._worker_task), return_when=asyncio.FIRST_COMPLETED
                )
                if not future.done():
                    raise RuntimeError("Database writer stopped before committing the write")
                await future
        except BaseException:
            if future is not None:
                if future.done() and not future.cancelled():
                    future.exception()  # Consume a worker failure before re-raising.
                else:
                    future.cancel()
            raise
        finally:
            self._submitting -= 1
            if not put_task.done():
                put_task.cancel()
                await asyncio.gather(put_task, return_exceptions=True)

        return future

    # ------------------------------------------------------------------
    # Internal worker
    # ------------------------------------------------------------------

    async def _worker_loop(self) -> None:
        """Long-running task: drain FIFO with a fresh session for each transaction."""
        log.debug("AsyncDatabaseWriter worker loop starting")
        try:
            while True:
                if (
                    self._stop_event.is_set()
                    and self._queue.empty()
                    and self._submitting == 0
                ):
                    break
                try:
                    job = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                self.last_wait_seconds = time.monotonic() - job.enqueued_at
                started = time.monotonic()
                try:
                    async with self._session_maker() as session:
                        await self._process_job(session, job)
                    self.completed_jobs += 1
                except Exception as exc:
                    if job.future is not None and not job.future.done():
                        job.future.set_exception(exc)
                    raise
                finally:
                    self.last_transaction_seconds = time.monotonic() - started
                    log.debug(
                        "Database write wait=%.3fs transaction=%.3fs",
                        self.last_wait_seconds,
                        self.last_transaction_seconds,
                    )
                    self._queue.task_done()
        finally:
            # A cancellation or a failed connection must not strand awaitable jobs.
            self._fail_pending_jobs()

        log.debug("AsyncDatabaseWriter worker loop exited cleanly")

    def _fail_pending_jobs(self) -> None:
        """Resolve pending waiters, including puts racing with a worker failure."""
        while not self._queue.empty():
            job = self._queue.get_nowait()
            if job.future is not None and not job.future.done():
                job.future.set_exception(RuntimeError("Database writer stopped before commit"))
            self._queue.task_done()

    @staticmethod
    async def _process_job(session: AsyncSession, job: _WriteJob) -> None:
        """Execute one job; commit on success, rollback and propagate on error."""
        session.info["writer_transaction"] = True
        try:
            await job.callback(session)
            await session.commit()
            if job.future is not None and not job.future.done():
                job.future.set_result(None)
        except asyncio.CancelledError:
            if job.future is not None and not job.future.done():
                job.future.set_exception(RuntimeError("Database write cancelled before commit"))
            await session.rollback()
            raise
        except Exception as exc:
            log.exception("AsyncDatabaseWriter: write job failed — rolling back")
            try:
                await session.rollback()
            except Exception:
                log.exception("AsyncDatabaseWriter: rollback itself failed")
            if job.future is not None and not job.future.done():
                job.future.set_exception(exc)
