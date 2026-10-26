"""Integration tests for League Team Ratings (ORTG/DRTG) caching and sync flow.

Verifies:
1. Cache retrieval latency (< 5 ms) under high-throughput request simulation.
2. Stale-While-Revalidate (SWR) non-blocking immediate return and async background revalidation.
3. LiveDaemon event-driven trigger during post_game_sync and nightly_audit pre-warming.
4. Graceful Degradation & Circuit Breaker fallback to SQLite snapshot on external API failure.
5. TeamRatingsRepository CRUD and idempotency in SQLite WAL mode.
"""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import time
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import TeamRating
from bot.database.repositories.team_ratings_repository import TeamRatingsRepository
from bot.presentation.grid_formatter import format_team_ratings_table
from bot.schemas.team import TeamAdvancedStatsDTO
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.cache_service import CacheService, calculate_team_ratings_ttl
from bot.services.live_daemon import LiveDaemon
from bot.services.nba_api_adapter import NBAApiAdapter
from bot.database.primary_history import rows


def _generate_sample_dtos(season: str = "2026-27") -> list[TeamAdvancedStatsDTO]:
    """Generate 30 valid TeamAdvancedStatsDTO instances."""
    dtos: list[TeamAdvancedStatsDTO] = []
    for idx, (tid, abbr) in enumerate(((row["team_id"],row["abbreviation"]) for row in rows("SELECT team_id,abbreviation FROM archive_current_team_membership WHERE season=? ORDER BY team_id", (season,))), 1):
        dtos.append(
            TeamAdvancedStatsDTO(
                team_id=tid,
                team_name=abbr,
                team_abbreviation=abbr,
                pace=99.5,
                ortg=round(118.0 - idx * 0.3, 1),
                drtg=round(108.0 + idx * 0.3, 1),
                net_rating=round((118.0 - idx * 0.3) - (108.0 + idx * 0.3), 1),
                pace_rank=idx,
                ortg_rank=idx,
                drtg_rank=idx,
                pts_per_game=112.5,
                opp_pts_per_game=110.2,
                is_preseason_empty=False,
                season=season,
            )
        )
    return dtos


@pytest.mark.asyncio
async def test_team_ratings_cache_performance_sub_5ms():
    """Verify team ratings are served from cache in under 5 ms under high request load."""
    cache = CacheService()
    adapter = NBAApiAdapter(cache_service=cache)
    sample_dtos = _generate_sample_dtos("2026-27")

    cache_key = "stats:league_team_ratings:2026-27"
    ttl = calculate_team_ratings_ttl("2026-27")
    assert ttl == 14400  # 4 hours adaptive TTL for active season

    # Pre-warm cache and adapter state
    await cache.set(cache_key, [d.model_dump() for d in sample_dtos], ttl=ttl)
    await adapter.get_league_team_ratings(season="2026-27")

    # Execute 100 consecutive requests to measure latency
    latencies: list[float] = []
    for _ in range(100):
        t0 = time.perf_counter()
        results = await adapter.get_league_team_ratings(season="2026-27")
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies.append(elapsed_ms)

        assert len(results) == 30
        assert results[0].team_id > 0
        assert results[0].ortg is not None

    avg_latency = sum(latencies) / len(latencies)
    p95_latency = sorted(latencies)[int(len(latencies) * 0.95)]

    # Must be strictly under 5 ms (in-memory cache is < 1 ms)
    assert avg_latency < 5.0, f"Average cache retrieval {avg_latency:.2f} ms exceeds 5 ms threshold"
    assert p95_latency < 5.0, f"P95 latency {p95_latency:.2f} ms exceeds 5 ms threshold"


@pytest.mark.asyncio
async def test_missing_sync_metadata_is_checked_once_per_cached_value():
    cache = CacheService()
    adapter = NBAApiAdapter(cache_service=cache)
    adapter._load_last_ratings_sync_time = AsyncMock()
    key = 'stats:league_team_ratings:2026-27'
    payload = [dto.model_dump() for dto in _generate_sample_dtos('2026-27')]
    await cache.set(key, payload, ttl=14400)
    for _ in range(100):
        assert len(await adapter.get_league_team_ratings('2026-27')) == 30
    assert adapter._load_last_ratings_sync_time.await_count == 1
    await cache.set(key, [dict(row) for row in payload], ttl=14400)
    await adapter.get_league_team_ratings('2026-27')
    assert adapter._load_last_ratings_sync_time.await_count == 2
    assert adapter.last_ratings_sync_time is None


@pytest.mark.asyncio
async def test_team_ratings_stale_while_revalidate():
    """Verify Stale-While-Revalidate returns stale data instantly and triggers async revalidation."""
    cache = CacheService()
    key = "stats:league_team_ratings:2026-27"

    revalidation_event = asyncio.Event()

    async def fake_revalidation() -> list[dict[str, Any]]:
        # Simulate slight network delay
        await asyncio.sleep(0.05)
        revalidation_event.set()
        return [{"team_id": 1610612738, "team_name": "Boston Celtics", "ortg": 125.0}]

    # Set an already-stale entry
    past_time = time.time() - 100.0
    await cache.set(key, [{"team_id": 1610612738, "team_name": "Old Stale", "ortg": 110.0}])
    # Artificially mark entry as stale
    async with cache._lock:
        cache._cache[key].expires_at = past_time

    # Call get_swr
    t0 = time.perf_counter()
    val, is_stale = await cache.get_swr(key, fake_revalidation, ttl=14400)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    # Must return immediately (< 5 ms) with stale value
    assert elapsed_ms < 5.0
    assert is_stale is True
    assert val[0]["team_name"] == "Old Stale"

    # Wait for background task to complete
    await asyncio.wait_for(revalidation_event.wait(), timeout=1.0)

    # Ensure fresh data is now in cache and is fresh
    fresh_val, fresh_stale = await cache.get_swr(key, None)
    assert fresh_stale is False
    assert fresh_val[0]["team_name"] == "Boston Celtics"
    assert fresh_val[0]["ortg"] == 125.0


@pytest.mark.asyncio
async def test_team_ratings_daemon_trigger_flow():
    """Verify LiveDaemon triggers team ratings refresh on post_game_sync and nightly_audit."""
    daemon = LiveDaemon()
    mock_provider = AsyncMock()
    mock_provider.refresh_league_team_ratings = AsyncMock(return_value=[])
    mock_provider.get_game_box_score = AsyncMock(return_value=None)
    mock_provider.get_standings = AsyncMock(return_value=None)
    del mock_provider.get_career_stats

    daemon.stats_provider = mock_provider

    # 1. Trigger post_game_sync for regular season game
    await daemon.post_game_sync(game_id="0022400555")
    mock_provider.refresh_league_team_ratings.assert_awaited_once()

    # Reset mock and verify preseason game is skipped
    mock_provider.refresh_league_team_ratings.reset_mock()
    await daemon.post_game_sync(game_id="0012400010")
    mock_provider.refresh_league_team_ratings.assert_not_called()

    # 2. Trigger nightly_audit
    mock_provider.refresh_league_team_ratings.reset_mock()
    await daemon.nightly_audit()
    mock_provider.refresh_league_team_ratings.assert_awaited_once()


@pytest.mark.asyncio
async def test_team_ratings_circuit_breaker_graceful_degradation(test_session: AsyncSession):
    """Verify that on external API failure, Circuit Breaker serves SQLite snapshot with badge."""
    repo = TeamRatingsRepository(test_session)
    sample_dtos = _generate_sample_dtos("2026-27")

    # Seed SQLite snapshot
    await repo.save_ratings(sample_dtos, season="2026-27")
    db_ratings = await repo.get_by_season("2026-27")
    assert len(db_ratings) == 30

    @asynccontextmanager
    async def mock_get_session():
        yield test_session

    cache = CacheService()
    adapter = NBAApiAdapter(cache_service=cache)

    # Simulate catastrophic API outage (e.g. HTTP 500 / 403 / Timeout)
    with patch("bot.database.session.get_session", mock_get_session):
        with patch.object(
            adapter,
            "_execute_with_resilience",
            side_effect=StatsServiceUnavailableError("stats.nba.com 500 Server Error"),
        ):
            # Cold call with force_refresh=True to bypass cache
            results = await adapter.get_league_team_ratings(season="2026-27", force_refresh=True)

            # Must NOT crash or return empty list
            assert len(results) == 30
            assert adapter.is_ratings_fallback is True
            assert adapter.last_ratings_sync_time is not None
            assert "МСК" in adapter.last_ratings_sync_time

            # Verify badge rendering in presentation layer
            rendered_text = format_team_ratings_table(
                teams=results,
                metric="ortg",
                page=1,
                per_page=10,
                sync_time=adapter.last_ratings_sync_time,
                is_fallback=adapter.is_ratings_fallback,
            )

            assert "<i>Данные на" in rendered_text
            assert "МСК" in rendered_text
            # Verify monospace line width constraint (<= 28 chars)
            pre_start = rendered_text.find("<pre>") + len("<pre>")
            pre_end = rendered_text.find("</pre>")
            grid_lines = rendered_text[pre_start:pre_end].strip().split("\n")
            for line in grid_lines:
                assert len(line) <= 28, f"Line length {len(line)} exceeds 28 characters: '{line}'"


@pytest.mark.asyncio
async def test_team_ratings_repository_idempotency(test_session: AsyncSession):
    """Verify TeamRatingsRepository save_ratings performs clean upsert without duplicates."""
    repo = TeamRatingsRepository(test_session)
    dtos = _generate_sample_dtos("2026-27")

    # Initial save
    count1 = await repo.save_ratings(dtos, season="2026-27")
    assert count1 == 30

    records1 = await repo.get_by_season("2026-27")
    assert len(records1) == 30

    # Modify values and save again (idempotent upsert)
    updated_dtos = [d.model_copy(update={"ortg": 120.5}) for d in dtos]

    count2 = await repo.save_ratings(updated_dtos, season="2026-27")
    assert count2 == 30

    records2 = await repo.get_by_season("2026-27")
    assert len(records2) == 30
    for r in records2:
        assert r.ortg == 120.5

    # Check last updated timestamp
    last_dt = await repo.get_last_updated("2026-27")
    assert last_dt is not None
    assert isinstance(last_dt, datetime)
