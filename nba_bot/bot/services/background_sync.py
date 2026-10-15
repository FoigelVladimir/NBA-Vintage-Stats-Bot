"""Bounded worker for durable refresh jobs. Only explicit registered handlers run."""
import asyncio
import logging
import random
import time
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from uuid import uuid4

from bot.database.repositories.sync import SyncRepository
from bot.schemas.sync import SnapshotInput
from bot.services.snapshot_publication import SnapshotPublicationService

logger = logging.getLogger(__name__)
SyncHandler = Callable[[dict], Awaitable[SnapshotInput]]


class BackgroundSyncWorker:
    def __init__(self, handlers: dict[str, SyncHandler], *, session_factory=None,
                 concurrency: int = 1, request_timeout: float = 90,
                 idle_seconds: float = 3, max_attempts: int = 3,
                 live_operations: frozenset[str] | None = None,
                 fallback_operations: frozenset[str] | None = None,
                 invalidate: Callable[[str], Awaitable[None]] | None = None):
        if not 1 <= concurrency <= 3 or request_timeout <= 0 or idle_seconds <= 0 or max_attempts < 1:
            raise ValueError("invalid bounded worker settings")
        if session_factory is None:
            from bot.database.session import get_session
            session_factory = get_session
        self.handlers = dict(handlers)
        self.session_factory = session_factory
        self.concurrency = concurrency
        self.request_timeout = request_timeout
        self.idle_seconds = idle_seconds
        self.max_attempts = max_attempts
        self.live_operations = live_operations
        self.fallback_operations = fallback_operations
        if live_operations is not None and concurrency < 2:
            raise ValueError("reserved live worker requires concurrency >= 2")
        if fallback_operations is not None and (concurrency != 3 or live_operations is None):
            raise ValueError("reserved fallback worker requires three lanes")
        self.invalidate = invalidate
        self.owner = uuid4().hex
        self._tasks: list[asyncio.Task] = []
        self._running = False
        self._wake = asyncio.Event()

    def notify(self) -> None:
        self._wake.set()

    async def run_once(self, worker_id: str = "0") -> bool:
        operations = self.live_operations if worker_id == "1" else (
            self.fallback_operations if worker_id == "2" else None)
        excluded = ((self.live_operations or frozenset()) | self.fallback_operations
                    if worker_id == "0" and self.fallback_operations is not None else frozenset())
        async with self.session_factory() as session:
            job = await SyncRepository(session).claim(
                f"{self.owner}:{worker_id}", lease_seconds=int(self.request_timeout) + 30,
                operations=operations, excluded_operations=excluded)
        if job is None:
            return False
        started = time.monotonic()
        if job.scheduled_at is not None:
            logger.info("[SYNC TIMING] job=%s operation=%s due=%s wait_ms=%d",
                        job.job_id, job.operation, job.scheduled_at.isoformat(),
                        max(0, (datetime.now(timezone.utc)-job.scheduled_at).total_seconds()*1000))
        from bot.services.refresh_policy import POLICIES
        from bot.services.request_budget import RefreshBudget, refresh_budget
        limit = POLICIES[job.operation].attempts if job.operation in POLICIES else 3
        initial = max(0, limit - job.network_attempts)
        budget = RefreshBudget(remaining=initial, priority=job.priority)
        budget_token = refresh_budget.set(budget)
        verification = False
        try:
            if initial == 0:
                async with self.session_factory() as session:
                    await SyncRepository(session).finish(job, error_code="network_attempt_limit", max_attempts=1)
                return True
            if job.arguments.get('team_id', 1) <= 0:
                async with self.session_factory() as session:
                    await SyncRepository(session).finish(job, error_code='internal_team_id', max_attempts=1)
                return True
            if job.arguments.get('player_id', 1) < 0:
                async with self.session_factory() as session:
                    await SyncRepository(session).finish(job, error_code='internal_player_id', max_attempts=1)
                return True
            if 'player_id' in job.arguments:
                from bot.database.models import PlayerStatusEvidence
                async with self.session_factory() as session:
                    evidence = await session.get(PlayerStatusEvidence, job.arguments['player_id'])
                    if evidence is not None and evidence.status in ('retired','historical'):
                        await SyncRepository(session).finish(job, error_code='confirmed_retirement', max_attempts=1)
                        return True
            handler = self.handlers.get(job.operation)
            if handler is None:
                async with self.session_factory() as session:
                    await SyncRepository(session).finish(job, error_code="unsupported_operation", max_attempts=1)
                return True
            from bot.services.live_request_window import live_request_allowed, final_recovery_allowed

            async with self.session_factory() as session:
                repo = SyncRepository(session)
                # PostGameRefreshScheduler uses priority 20 for bounded calendar
                # verification. It is independent of the continuous LIVE lane.
                verification = job.operation.removesuffix("_fallback") == "get_scoreboard" and job.priority <= 20
                if job.operation.removesuffix("_fallback") == "get_game_box_score" :
                    verification = await final_recovery_allowed(repo, job.arguments)
                if not verification and not await live_request_allowed(repo, job.operation, job.arguments):
                    await repo.finish(job, error_code="live_window_closed", max_attempts=1)
                    return True
            if job.attempts > self.max_attempts:
                async with self.session_factory() as session:
                    await SyncRepository(session).finish(job, error_code="attempt_limit", max_attempts=1)
                return True
            observation = await asyncio.wait_for(handler(job.arguments), timeout=self.request_timeout)
            expected_key = job.data_key
            if job.operation in ("get_scoreboard_fallback", "get_game_box_score_fallback"):
                from bot.schemas.operations import request_key
                expected_key = request_key(job.operation.removesuffix("_fallback"), job.arguments)
            if not isinstance(observation, SnapshotInput) or observation.data_key != expected_key:
                raise ValueError("handler returned wrong snapshot contract/key")
            async with self.session_factory() as session:
                _, accepted, reason = await SnapshotPublicationService(session).publish(observation, job=job)
                logger.info("Snapshot job=%s operation=%s accepted=%s reason=%s",
                            job.job_id, job.operation, accepted, reason)
                if reason == "lease_lost":
                    return True
                await SyncRepository(session).finish(job, error_code=None if accepted else reason,
                    network_attempts=initial - budget.remaining,
                    retry_seconds=300 if verification and job.operation.removesuffix("_fallback") == "get_game_box_score"
                    else 60 * (2 ** min(job.attempts - 1, 5)),
                    max_attempts=1 if reason == "source_disputed" else self.max_attempts)
                # Apply storage limits continuously, including rejected observations.
                await SyncRepository(session).cleanup()
                if accepted and job.operation == 'get_standings':
                    from bot.database.team_metadata import publish_standings_metadata
                    try:
                        await publish_standings_metadata(session,observation)
                    except Exception as exc:
                        logger.warning('Accepted standings metadata update failed: %s',type(exc).__name__)
            if accepted and self.invalidate:
                # Publication already committed: an optional cache error cannot retry source writes.
                try:
                    await self.invalidate(expected_key)
                except Exception as exc:
                    logger.warning("Local cache invalidation failed: %s", type(exc).__name__)
        except asyncio.CancelledError:
            async with self.session_factory() as session:
                await SyncRepository(session).release(job, network_attempts=initial - budget.remaining)
            raise
        except Exception as exc:
            # Raw request errors can contain URLs/credentials; persist only the class name.
            from bot.services.finance import FinanceNotReady
            from bot.services.source_policy import SourceBackpressure
            logger.warning("Refresh failed job=%s operation=%s arguments=%s attempt=%s error=%s",
                           job.job_id, job.operation, job.arguments, job.attempts, type(exc).__name__)
            async with self.session_factory() as session:
                from bot.services.active_career_source import (
                    CareerAbsenceUnconfirmedError,
                )
                from bot.services.nba_web_boxscore import UnsynchronizedBoxScoreError
                from bot.services.raw_boxscore import BoxScoreReferencePendingError
                if isinstance(exc, CareerAbsenceUnconfirmedError):
                    await SyncRepository(session).finish(job, error_code="career_absence_unconfirmed",
                        network_attempts=initial - budget.remaining,
                        retry_seconds=7 * 86400, max_attempts=1)
                    return True
                if isinstance(exc, (UnsynchronizedBoxScoreError, BoxScoreReferencePendingError)):
                    await SyncRepository(session).finish(job, error_code=type(exc).__name__,
                        network_attempts=initial - budget.remaining,
                        retry_seconds=300 if verification and job.operation.removesuffix("_fallback") == "get_game_box_score" else 30, max_attempts=self.max_attempts)
                    return True
                if isinstance(exc, FinanceNotReady):
                    from datetime import timedelta
                    from math import ceil
                    now = datetime.now(timezone.utc)
                    retry = now.replace(hour=6, minute=0, second=0, microsecond=0)
                    if retry <= now:
                        retry += timedelta(days=1)
                    await SyncRepository(session).finish(job, error_code="finance_accounting_unverified",
                        network_attempts=initial - budget.remaining,
                        retry_seconds=max(1, ceil((retry - now).total_seconds())), max_attempts=1)
                    return True
                if isinstance(exc, SourceBackpressure):
                    from datetime import timedelta
                    now = datetime.now(timezone.utc)
                    pause_key = "source-pause:" + exc.origin
                    previous_pause = await SyncRepository(session).latest(pause_key)
                    if previous_pause is None or datetime.fromisoformat(previous_pause.payload["until"]) <= now:
                        await SnapshotPublicationService(session).publish(SnapshotInput(
                            data_key=pause_key, kind="source_pause",
                            payload={"status": exc.status, "until": (now + timedelta(seconds=exc.retry_seconds)).isoformat()},
                            source="internal:transport", source_version="1", source_family="internal", fetched_at=now))
                await SyncRepository(session).finish(job, error_code=f"source_http_{exc.status}" if isinstance(exc, SourceBackpressure) and exc.status else type(exc).__name__,
                    network_attempts=initial - budget.remaining,
                    retry_seconds=exc.retry_seconds if isinstance(exc, SourceBackpressure) else int(60 * 2 ** min(job.attempts - 1, 5) + random.uniform(0, 5)),
                    max_attempts=1 if budget.remaining == 0 else self.max_attempts,
                    consume_attempt=not isinstance(exc, SourceBackpressure) or exc.attempted)
        finally:
            logger.info("[SYNC TIMING] job=%s operation=%s elapsed_ms=%d",
                        job.job_id, job.operation, (time.monotonic()-started)*1000)
            refresh_budget.reset(budget_token)
        return True

    async def _run(self, worker_id: str) -> None:
        while self._running:
            try:
                self._wake.clear()
                worked = await self.run_once(worker_id)
                if not worked:
                    try:
                        await asyncio.wait_for(self._wake.wait(), self.idle_seconds)
                    except asyncio.TimeoutError:
                        pass
            except asyncio.CancelledError:
                break
            except Exception as exc:
                # A repository failure is not permission to kill unrelated work.
                logger.warning("Refresh worker storage error: %s", type(exc).__name__)
                await asyncio.sleep(self.idle_seconds)

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._tasks = [asyncio.create_task(self._run(str(index))) for index in range(self.concurrency)]

    async def shutdown(self) -> None:
        self._running = False
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()
