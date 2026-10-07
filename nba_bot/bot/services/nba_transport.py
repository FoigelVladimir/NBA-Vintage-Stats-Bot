"""Blocking NBA clients, bounded transport and response normalization."""
import asyncio
from enum import Enum
import logging
import random
import time
from typing import Any, Optional
import requests
from nba_api.live.nba.endpoints import scoreboard, boxscore
from bot.services.base_stats_provider import StatsServiceUnavailableError

logger = logging.getLogger(__name__)

class CircuitState(str, Enum):
    """States for external network Circuit Breaker state machine."""
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    """Circuit Breaker pattern implementation protecting worker pool from cascading failures."""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 120.0,
    ) -> None:
        """Initialize circuit breaker with failure threshold and recovery timeout in seconds."""
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time: float = 0.0

    def can_execute(self) -> bool:
        """Check whether request execution is permitted by circuit breaker state."""
        now = time.time()
        if self.state == CircuitState.OPEN:
            if now - self.last_failure_time >= self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        return True

    def record_success(self) -> None:
        """Record successful invocation, resetting failures and closing circuit."""
        self.failure_count = 0
        self.state = CircuitState.CLOSED

    def record_failure(self) -> None:
        """Record failed invocation. Opens circuit when failure threshold reached."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN

    def reset(self) -> None:
        """Reset circuit breaker back to initial CLOSED state."""
        self.failure_count = 0
        self.state = CircuitState.CLOSED
        self.last_failure_time = 0.0

def safe_extract_result_set(raw_data: dict, target_name: Optional[str] = None) -> dict:
    """Safely extract target result set from heterogeneous NBA API responses (resultSet vs resultSets)."""
    if not isinstance(raw_data, dict):
        raise StatsServiceUnavailableError("Неизвестная структура ответа NBA API")
    if "resultSet" in raw_data:
        rs = raw_data["resultSet"]
        return rs if isinstance(rs, dict) else {}
    if "resultSets" in raw_data:
        sets = raw_data["resultSets"]
        if not isinstance(sets, list):
            return {}
        if target_name:
            for s in sets:
                if isinstance(s, dict) and s.get("name") == target_name:
                    return s
            if len(sets) == 1 and isinstance(sets[0], dict):
                return sets[0]
            return {}
        return sets[0] if (sets and isinstance(sets[0], dict)) else {}
    raise StatsServiceUnavailableError("Неизвестная структура ответа NBA API")



def result_rows(result_set: dict) -> list[dict]:
    """Convert a Stats result set without replacing missing values with zero."""
    return [dict(zip(result_set.get("headers", []), row)) for row in result_set.get("rowSet", [])]


class NBATransport:
    def __init__(self, *, proxy=None, headers=None, scoreboard_client=None, boxscore_client=None):
        self.proxy = proxy
        self.headers = headers or {}
        self.scoreboard_client = scoreboard_client or scoreboard.ScoreBoard
        self.boxscore_client = boxscore_client or boxscore.BoxScore
        self._semaphore = asyncio.Semaphore(1)
        self._cdn_semaphore = asyncio.Semaphore(2)
        self._last_request_time = 0.0
        self._min_request_interval = 2.0
        self.circuit_breaker = CircuitBreaker()

    async def execute(self, sync_func, *args, **kwargs) -> Any:
        """Execute a blocking nba_api callable in a worker thread with backoff, rate limiting and circuit breaker."""
        if not self.circuit_breaker.can_execute():
            logger.warning("[CircuitBreaker OPEN] Rejecting request immediately to protect worker thread pool.")
            raise StatsServiceUnavailableError("Предохранитель сети разомкнут (stats.nba.com временно недоступен)")

        async with self._semaphore:
            # Respect rate limiter interval
            now = time.time()
            elapsed = now - self._last_request_time
            if elapsed < self._min_request_interval:
                await asyncio.sleep(self._min_request_interval - elapsed)

            max_attempts = 3
            backoff_base = 1.5

            for attempt in range(1, max_attempts + 1):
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
                    logger.warning(
                        f"[NBA API Attempt {attempt}/{max_attempts}] Request failed: {exc}. "
                        f"Retrying..."
                    )
                    if attempt == max_attempts:
                        self.circuit_breaker.record_failure()
                        logger.error(f"[NBA API Error] All {max_attempts} attempts failed.")
                        raise StatsServiceUnavailableError() from exc

                    jitter = random.uniform(0.1, 0.5)
                    delay = (backoff_base ** attempt) + jitter
                    await asyncio.sleep(delay)
                except Exception as exc:
                    # Malformed/empty response parsing errors will not improve by
                    # repeating the same request; return control to the fallback.
                    self.circuit_breaker.record_failure()
                    logger.error("[NBA API Error] Non-retryable response failure: %s", exc)
                    raise StatsServiceUnavailableError(
                        "NBA API вернул ответ, который не удалось обработать"
                    ) from exc

    async def live(self, game_id=None):
        headers = {key: value for key, value in self.headers.items()
                   if key in ("User-Agent", "Accept", "Origin", "Referer")}
        client = self.scoreboard_client if game_id is None else self.boxscore_client
        kwargs = dict(proxy=self.proxy, headers=headers, timeout=5)
        if game_id is not None:
            kwargs["game_id"] = game_id
        async with self._cdn_semaphore:
            pending = asyncio.create_task(asyncio.to_thread(lambda: client(**kwargs).get_dict()))
            try:
                return await asyncio.shield(pending)
            except asyncio.CancelledError:
                await asyncio.gather(pending, return_exceptions=True)
                raise
