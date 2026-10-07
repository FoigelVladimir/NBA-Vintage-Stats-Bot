"""High-performance in-memory caching service for statistics slices with SWR support."""
import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any, Optional
from bot.utils.season import current_season

logger = logging.getLogger(__name__)

TEAM_RATINGS_TTL = 14400  # 4 hours static-adaptive TTL for active season


class CacheEntry:
    """Container for cached value with optional expiration timestamp and SWR tracking."""

    __slots__ = ("value", "expires_at", "created_at")

    def __init__(self, value: Any, expires_at: Optional[float] = None) -> None:
        self.value = value
        self.expires_at = expires_at
        self.created_at = time.time()

    @property
    def is_expired(self) -> bool:
        """Check if cache entry has expired."""
        if self.expires_at is None:
            return False
        return time.time() > self.expires_at

    @property
    def is_stale(self) -> bool:
        """Alias for is_expired indicating entry is stale and eligible for revalidation."""
        return self.is_expired


class CacheService:
    """Async-compatible in-memory caching service with TTL and Stale-While-Revalidate (SWR) support."""

    def __init__(self) -> None:
        self._cache: dict[str, CacheEntry] = {}
        self._lock = asyncio.Lock()
        self._tasks: dict[str, asyncio.Task] = {}
        self._closed = False

    @staticmethod
    def build_key(player_id: int, scope: str, sub_key: Optional[str] = None) -> str:
        """Construct structured cache key following the stats:{player_id}:{scope}:{sub_key} convention."""
        if sub_key:
            return f"stats:{player_id}:{scope}:{sub_key}"
        return f"stats:{player_id}:{scope}"

    async def get(self, key: str, allow_stale: bool = False) -> Optional[Any]:
        """Retrieve value from cache if present and not expired (or stale if allow_stale=True)."""
        async with self._lock:
            entry = self._cache.get(key)
            if not entry:
                return None

            if entry.is_expired and not allow_stale:
                del self._cache[key]
                return None

            return entry.value

    async def get_swr(
        self,
        key: str,
        revalidate_coro_fn: Optional[Callable[[], Awaitable[Any]]] = None,
        ttl: Optional[int] = None,
    ) -> tuple[Optional[Any], bool]:
        """Retrieve value with Stale-While-Revalidate (SWR) semantics.

        Args:
            key: Cache key.
            revalidate_coro_fn: Optional async callable triggered in background if data is stale.
            ttl: TTL to apply when updating cache during revalidation.

        Returns:
            tuple (value, is_stale):
            - If present and fresh: (value, False)
            - If present and stale: (value, True) with background revalidation spawned
            - If absent: (None, False)
        """
        async with self._lock:
            entry = self._cache.get(key)
            if not entry:
                return None, False

            val = entry.value
            is_stale = entry.is_stale

            if is_stale and revalidate_coro_fn is not None:
                if not self._closed and key not in self._tasks:

                    async def _background_revalidation() -> None:
                        try:
                            logger.info(f"🔄 [SWR] Starting background revalidation for key: {key}")
                            fresh_val = await revalidate_coro_fn()
                            if fresh_val is not None and self._tasks.get(key) is asyncio.current_task():
                                await self.set(key, fresh_val, ttl=ttl)
                                logger.info(f"✅ [SWR] Background revalidation succeeded for key: {key}")
                        except Exception as exc:
                            logger.warning(f"⚠️ [SWR] Background revalidation failed for {key}: {exc}")
                        finally:
                            if self._tasks.get(key) is asyncio.current_task():
                                self._tasks.pop(key, None)

                    task = asyncio.create_task(_background_revalidation())
                    self._tasks[key] = task

            return val, is_stale

    def is_revalidating(self, key: str) -> bool:
        """Check if background revalidation is in-flight for key."""
        return key in self._tasks

    @staticmethod
    def calculate_team_ratings_ttl(season: Optional[str] = None) -> int:
        """Calculate adaptive cache TTL for league team ratings."""
        return calculate_team_ratings_ttl(season)

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Store value in cache with optional TTL in seconds."""
        expires_at = (time.time() + ttl) if ttl is not None else None
        async with self._lock:
            self._cache[key] = CacheEntry(value=value, expires_at=expires_at)

    async def delete(self, key: str) -> None:
        """Evict a specific key from cache."""
        async with self._lock:
            self._cache.pop(key, None)
            task = self._tasks.pop(key, None)
            if task is not None:
                task.cancel()
        if task is not None:
            await asyncio.gather(task, return_exceptions=True)

    async def invalidate(self, key: str) -> None:
        """Evict/invalidate a specific key from cache."""
        await self.delete(key)

    async def invalidate_prefix(self, prefix: str) -> None:
        """Evict related values and cancel their refreshes before returning."""
        tasks = []
        async with self._lock:
            for key in self._cache.keys() | self._tasks.keys():
                if key.startswith(prefix):
                    self._cache.pop(key, None)
                    task = self._tasks.pop(key, None)
                    if task is not None:
                        task.cancel()
                        tasks.append(task)
        await asyncio.gather(*tasks, return_exceptions=True)

    async def clear(self) -> None:
        """Purge all entries from cache."""
        async with self._lock:
            self._cache.clear()
            tasks = list(self._tasks.values())
            self._tasks.clear()
            for task in tasks:
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def shutdown(self) -> None:
        """Cancel and join SWR work before its providers and database are closed."""
        self._closed = True
        await self.clear()

    async def size(self) -> int:
        """Return total number of non-expired cached items."""
        async with self._lock:
            # Clean expired items on size check
            now = time.time()
            expired_keys = [k for k, v in self._cache.items() if v.expires_at and now > v.expires_at]
            for k in expired_keys:
                del self._cache[k]
            return len(self._cache)


def calculate_scoreboard_ttl(scoreboard: Any, now: Optional[Any] = None) -> int:
    """Calculate adaptive dynamic cache TTL based on game states and tip-off time.

    - Active games (at least one LIVE): 45 seconds.
    - Completed day (all FINAL and total_games > 0): 43200 seconds (12 hours).
    - Start-Time Aware TTL: If all games are SCHEDULED, but current time has exceeded
      start_time_utc of at least one game: 30 seconds.
    - Upcoming day (all SCHEDULED and none started yet): 900 seconds (15 minutes).
    - Default / mixed / empty: 900 seconds (15 minutes).
    """
    from datetime import datetime, timezone
    from bot.schemas.scoreboard import GameStatus

    games = getattr(scoreboard, "games", [])
    if not games:
        return 900

    if any(getattr(g, "status", None) == GameStatus.LIVE for g in games):
        return 45
    if all(getattr(g, "status", None) == GameStatus.FINAL for g in games):
        return 43200

    # Start-Time Aware TTL: check if any scheduled game has reached or passed its start time
    current_time_utc = now if now is not None else datetime.now(timezone.utc)
    if isinstance(current_time_utc, datetime):
        if current_time_utc.tzinfo is None:
            current_time_utc = current_time_utc.replace(tzinfo=timezone.utc)
        else:
            current_time_utc = current_time_utc.astimezone(timezone.utc)

    for g in games:
        if getattr(g, "status", None) == GameStatus.SCHEDULED:
            st = getattr(g, "start_time_utc", None)
            if st is not None:
                if isinstance(st, str):
                    try:
                        st = datetime.fromisoformat(st)
                    except Exception:
                        st = None
                if isinstance(st, datetime):
                    st_utc = st if st.tzinfo is not None else st.replace(tzinfo=timezone.utc)
                    st_utc = st_utc.astimezone(timezone.utc)
                    if isinstance(current_time_utc, datetime) and current_time_utc >= st_utc:
                        return 30

    if all(getattr(g, "status", None) == GameStatus.SCHEDULED for g in games):
        return 900
    return 900


def calculate_boxscore_ttl(box_score: Any) -> int:
    """Calculate adaptive dynamic cache TTL for game box score based on status.

    - LIVE-matches: ultra-short TTL = 30 seconds;
    - SCHEDULED: TTL = 30 seconds; games may start between user refreshes;
    - FINAL:
        * With player statistics (PTS > 0): long-term TTL = 12 hours (43 200 seconds);
        * Empty protocol (PTS == 0): emergency short TTL = 120 seconds.
    """
    status = getattr(box_score, "status", "")
    if hasattr(status, "value"):
        status_val = status.value.lower()
    else:
        status_val = str(status or "").lower()

    if status_val == "live":
        return 30
    elif status_val == "scheduled":
        return 30
    elif status_val == "final":
        has_stats = False
        for team_attr in ("home_team", "away_team"):
            team = getattr(box_score, team_attr, None)
            if not team:
                continue
            if getattr(team, "total_score", 0) > 0:
                has_stats = True
                break
            all_p = getattr(team, "all_players", []) or []
            if any(getattr(p, "pts", 0) > 0 for p in all_p):
                has_stats = True
                break
        if has_stats:
            return 43200
        return 120
    return 900


def calculate_team_ratings_ttl(season: Optional[str] = None) -> int:
    """Calculate adaptive cache TTL for league team ratings.

    - Active season ('2026-27' or None): 4 hours (14 400 seconds) for fresh metrics.
    - Historical/archived seasons: 12 hours (43 200 seconds) as historical data is immutable.
    """
    if season and season not in (current_season(), "current"):
        return 43200
    return TEAM_RATINGS_TTL


