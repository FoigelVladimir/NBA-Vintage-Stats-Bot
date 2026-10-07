"""Integration and benchmark tests for the CacheService."""
import asyncio
import time
import pytest
from bot.services.cache_service import CacheService


@pytest.mark.asyncio
async def test_cache_set_and_get():
    """Verify basic set and get operations."""
    cache = CacheService()
    key = cache.build_key(2544, "bio")
    await cache.set(key, {"name": "LeBron James"}, ttl=60)

    val = await cache.get(key)
    assert val == {"name": "LeBron James"}


@pytest.mark.asyncio
async def test_cache_ttl_expiration():
    """Verify expired cache items return None."""
    cache = CacheService()
    key = cache.build_key(2544, "current_season")
    await cache.set(key, {"season": "2024-25"}, ttl=1)

    # Immediately available
    assert await cache.get(key) is not None

    # Wait for expiration
    await asyncio.sleep(1.1)
    assert await cache.get(key) is None


@pytest.mark.asyncio
async def test_cache_permanent_storage():
    """Verify items with TTL=None persist indefinitely."""
    cache = CacheService()
    key = cache.build_key(893, "career")
    await cache.set(key, {"career_pts": 32292}, ttl=None)

    assert await cache.get(key) == {"career_pts": 32292}


@pytest.mark.asyncio
async def test_cache_sub_50ms_latency_benchmark():
    """Verify cache retrieval latency is strictly under 50ms (typically under 1ms)."""
    cache = CacheService()
    key = cache.build_key(2544, "benchmark")
    await cache.set(key, {"data": "test_payload"}, ttl=3600)

    # Measure 100 consecutive lookups
    t_start = time.perf_counter()
    for _ in range(100):
        val = await cache.get(key)
        assert val is not None
    t_elapsed = time.perf_counter() - t_start

    avg_latency_ms = (t_elapsed / 100.0) * 1000.0
    print(f"\nAverage cache latency: {avg_latency_ms:.3f} ms")
    assert avg_latency_ms < 50.0  # Acceptance Criteria: < 50 ms


@pytest.mark.asyncio
async def test_cache_key_builder():
    """Verify structured key generation."""
    assert CacheService.build_key(2544, "bio") == "stats:2544:bio"
    assert CacheService.build_key(2544, "season_detail", "2012-13") == "stats:2544:season_detail:2012-13"


async def test_swr_coalesces_and_publishes_with_ttl(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr("bot.services.cache_service.time.time", lambda: now[0])
    cache = CacheService()
    await cache.set("key", "old", ttl=1)
    now[0] += 2
    started, finish = asyncio.Event(), asyncio.Event()
    calls = []
    async def refresh():
        calls.append(1)
        started.set()
        await finish.wait()
        return "new"
    assert await cache.get_swr("key", refresh, ttl=10) == ("old", True)
    await started.wait()
    assert await cache.get_swr("key", refresh, ttl=10) == ("old", True)
    assert calls == [1]
    finish.set()
    await asyncio.sleep(0)
    assert await cache.get("key") == "new"
    now[0] += 11
    assert await cache.get("key") is None
    await cache.shutdown()


async def test_swr_shutdown_joins_cancellation():
    cache = CacheService()
    await cache.set("key", "old", ttl=-1)
    started, cancelled = asyncio.Event(), asyncio.Event()
    async def refresh():
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()
    await cache.get_swr("key", refresh)
    await started.wait()
    await cache.shutdown()
    assert cancelled.is_set()
    assert not cache.is_revalidating("key")
    assert await cache.size() == 0


async def test_invalidated_refresh_cannot_republish_even_if_it_swallows_cancellation():
    cache = CacheService()
    await cache.set("player:1", "old", ttl=-1)
    started = asyncio.Event()
    async def refresh():
        started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            return "obsolete"
    await cache.get_swr("player:1", refresh)
    await started.wait()
    # A normal lookup evicts the stale entry, but invalidation must still cancel its task.
    assert await cache.get("player:1") is None
    await cache.invalidate_prefix("player:")
    assert not cache.is_revalidating("player:1")
    assert await cache.get("player:1") is None
    await cache.shutdown()
