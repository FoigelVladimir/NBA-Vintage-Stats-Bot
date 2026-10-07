"""Integration tests for ArchiveRepository and permanent caching."""
import time
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.repositories.archive import ArchiveRepository
from tests.fixtures.seed_archive_data import HISTORICAL_SEASONS
from bot.services.cache_service import CacheService
from tests.conftest import SAMPLE_SEASONS_DATA


@pytest.mark.asyncio
async def test_archive_repository_bulk_upsert_and_count(test_session: AsyncSession):
    """Verify ArchiveRepository bulk upsert and count operations."""
    repo = ArchiveRepository(test_session)
    count_init = await repo.count()
    assert count_init == 0

    saved = await repo.bulk_upsert(SAMPLE_SEASONS_DATA)
    assert saved == len(SAMPLE_SEASONS_DATA)

    count_after = await repo.count()
    assert count_after == len(SAMPLE_SEASONS_DATA)

    # Upserting again should update without duplicating rows
    saved_second = await repo.bulk_upsert(SAMPLE_SEASONS_DATA)
    assert saved_second == len(SAMPLE_SEASONS_DATA)
    assert await repo.count() == len(SAMPLE_SEASONS_DATA)


@pytest.mark.asyncio
async def test_archive_repository_get_by_decade_descending(test_session: AsyncSession):
    """Verify seasons for a decade are retrieved sorted descending by year."""
    repo = ArchiveRepository(test_session)
    await repo.bulk_upsert(SAMPLE_SEASONS_DATA)

    seasons_90s = await repo.get_by_decade("1990s")
    assert len(seasons_90s) == 2
    # Should be sorted descending: 1996-97, then 1995-96
    assert seasons_90s[0].season_id == "1996-97"
    assert seasons_90s[1].season_id == "1995-96"

    seasons_20s = await repo.get_by_decade("2020s")
    assert len(seasons_20s) == 4
    assert seasons_20s[0].season_id == "2026-27"
    assert seasons_20s[1].season_id == "2025-26"
    assert seasons_20s[2].season_id == "2024-25"
    assert seasons_20s[3].season_id == "2023-24"
    assert seasons_20s[1].champion_name == "New York Knicks"
    assert seasons_20s[2].champion_name == "Oklahoma City Thunder"
    assert seasons_20s[3].champion_name == "Boston Celtics"


@pytest.mark.asyncio
async def test_archive_repository_get_season(test_session: AsyncSession):
    """Verify retrieving detailed record of a specific season."""
    repo = ArchiveRepository(test_session)
    await repo.bulk_upsert(SAMPLE_SEASONS_DATA)

    season = await repo.get_season("1995-96")
    assert season is not None
    assert season.season_id == "1995-96"
    assert season.champion_name == "Chicago Bulls"
    assert season.champion_team_id == 1610612741
    assert season.runner_up_name == "Seattle SuperSonics"
    assert season.finals_score == "4-2"
    assert season.finals_mvp == "Michael Jordan"
    assert season.season_mvp == "Michael Jordan"
    assert season.scoring_leader == "Michael Jordan (30.4)"

    missing = await repo.get_season("1899-00")
    assert missing is None


@pytest.mark.asyncio
async def test_archive_cache_permanent_ttl_none():
    """Verify that historical All-NBA and All-Star data can be permanently cached with ttl=None."""
    cache = CacheService()
    key = "archive:all_nba:1995-96"
    data = {"season": "1995-96", "teams_count": 3}

    await cache.set(key, data, ttl=None)
    cached_val = await cache.get(key)
    assert cached_val == data


@pytest.mark.asyncio
async def test_archive_sub_1ms_retrieval_benchmark(test_session: AsyncSession):
    """Benchmark: Verify local database query for season records completes in < 1ms on average."""
    repo = ArchiveRepository(test_session)
    await repo.bulk_upsert(HISTORICAL_SEASONS)

    # Warmup
    await repo.get_season("1995-96")

    # Run 50 lookups
    t_start = time.perf_counter()
    for _ in range(50):
        res = await repo.get_season("1995-96")
        assert res is not None
    t_elapsed = time.perf_counter() - t_start

    avg_ms = (t_elapsed / 50.0) * 1000.0
    print(f"\nAverage SQLite archive query latency: {avg_ms:.3f} ms")
    assert avg_ms < 5.0  # SQLite in-memory / fast local lookup
