"""Bounded NBA Stats HTTP execution; parsing and persistence belong elsewhere."""
import asyncio
import logging
import random
import time
from collections.abc import Callable
from typing import ParamSpec, Protocol, TypeVar
import requests
from bot.services.request_budget import PriorityRequestGate
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.source_policy import SourceBackpressure, http_backpressure
logger = logging.getLogger(__name__)

P = ParamSpec("P")
T = TypeVar("T")


class Breaker(Protocol):
    @property
    def state(self) -> str: ...
    def can_execute(self) -> bool: ...
    def record_success(self) -> None: ...
    def record_failure(self) -> None: ...


class StatsTransportState(Protocol):
    _blocked_until: float
    _blocked_status: int | None
    _stats_gate: PriorityRequestGate
    _min_request_interval: float
    _last_request_time: float
    circuit_breaker: Breaker


async def execute_stats_request(self: StatsTransportState, sync_func: Callable[P, T],
                                *args: P.args, **kwargs: P.kwargs) -> T:
    """Execute a blocking nba_api callable in a worker thread with backoff, rate limiting and circuit breaker."""
    from bot.services.source_policy import SourceBackpressure, http_backpressure
    if time.time() < self._blocked_until:
        raise SourceBackpressure(self._blocked_status, max(1, int(self._blocked_until-time.time())), attempted=False)
    if not self.circuit_breaker.can_execute():
        logger.warning("[CircuitBreaker OPEN] Rejecting request immediately to protect worker thread pool.")
        raise SourceBackpressure(None, 120, attempted=False)

    # Each retry re-enters priority admission; a long batch cannot monopolize LIVE.
    from bot.services.request_budget import refresh_budget
    budget = refresh_budget.get()
    if budget is not None and budget.remaining == 0:
        budget.consume()
    max_attempts = min(3, budget.remaining) if budget is not None else 3
    if self.circuit_breaker.state == "HALF_OPEN":
        max_attempts = 1
    backoff_base = 1.5
    for attempt in range(1, max_attempts + 1):
        async with self._stats_gate.acquire(self._min_request_interval):
            if time.time() < self._blocked_until:
                raise SourceBackpressure(self._blocked_status, max(1, int(self._blocked_until-time.time())), attempted=False)
            if not self.circuit_breaker.can_execute():
                raise SourceBackpressure(None, 120, attempted=False)
            # Respect rate limiter interval
            try:
                self._last_request_time = time.time()
                # Execute synchronous requests call in worker thread
                request_task = asyncio.create_task(asyncio.to_thread(sync_func, *args, **kwargs))
                try:
                    result = await asyncio.shield(request_task)
                except asyncio.CancelledError:
                    # Do not release the request budget while a synchronous request still runs.
                    await asyncio.gather(request_task, return_exceptions=True)
                    raise
                from bot.services.source_observation import observe_response
                observe_response("nba_stats", result)
                self.circuit_breaker.record_success()
                return result
            except (requests.exceptions.RequestException, TimeoutError) as exc:
                pressure = http_backpressure(getattr(exc, 'response', None))
                if pressure:
                    self._blocked_until = time.time()+pressure.retry_seconds
                    self._blocked_status = pressure.status
                    raise pressure from exc
                logger.warning(
                    f"[NBA API Attempt {attempt}/{max_attempts}] Request failed: {type(exc).__name__}. "
                    f"Retrying..."
                )
                if attempt == max_attempts:
                    self.circuit_breaker.record_failure()
                    logger.error(f"[NBA API Error] All {max_attempts} attempts failed.")
                    raise StatsServiceUnavailableError() from exc

                jitter = random.uniform(0.1, 0.5)
                delay = (backoff_base ** attempt) + jitter
                # The gate is released before waiting for the next attempt.
            except StatsServiceUnavailableError:
                raise
            except Exception as exc:
                # Malformed/empty response parsing errors will not improve by
                # repeating the same request; return control to the fallback.
                self.circuit_breaker.record_failure()
                logger.error("[NBA API Error] Non-retryable response failure: %s", type(exc).__name__)
                raise StatsServiceUnavailableError(
                    "NBA API вернул ответ, который не удалось обработать"
                ) from exc
        await asyncio.sleep(delay)

    raise StatsServiceUnavailableError("No source attempt was made")
