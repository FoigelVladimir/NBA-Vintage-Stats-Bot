"""Bounded NBA Stats HTTP execution; parsing and persistence belong elsewhere."""
import asyncio
import logging
import random
import time
from collections.abc import Callable
from typing import Final, ParamSpec, Protocol, TypeVar
from urllib.parse import urlsplit
import requests
from bot.services.request_budget import PriorityRequestGate
from bot.services.base_stats_provider import StatsServiceUnavailableError
logger = logging.getLogger(__name__)

P = ParamSpec("P")
T = TypeVar("T")


NBA_HEADERS: Final[dict[str, str]] = {
    "Host": "stats.nba.com",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate, br",
    "Referer": "https://www.nba.com/",
    "Origin": "https://www.nba.com",
    "Connection": "keep-alive",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-site",
}



class CheckedStatsSession(requests.Session):
    """The SDK normally hides HTTP failures behind a JSON error; preserve the status."""
    def send(self, request: requests.PreparedRequest, **kwargs: object) -> requests.Response:
        started = time.monotonic()
        response = super().send(request, **kwargs)
        endpoint = urlsplit(request.url or "").path.rsplit("/", 1)[-1]
        logger.info("[STATS HTTP] endpoint=%s http=%s duration_ms=%d", endpoint,
            response.status_code, (time.monotonic()-started)*1000)
        response.raise_for_status()
        return response


def install_checked_stats_session() -> None:
    from nba_api.stats.library.http import NBAStatsHTTP
    if not isinstance(NBAStatsHTTP.get_session(), CheckedStatsSession):
        session = CheckedStatsSession()
        session.trust_env = False
        NBAStatsHTTP.set_session(session)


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
