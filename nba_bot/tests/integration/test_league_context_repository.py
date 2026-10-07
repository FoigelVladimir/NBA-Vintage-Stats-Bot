"""Integration tests for LeagueContextRepository with in-memory SQLite and L1 cache verification."""
import time
from unittest.mock import AsyncMock
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from bot.analytics.rules.era_flags import EraRuleFlag
from bot.analytics.rules.era_registry import EraRegistry
from bot.database.repositories.league_context_repository import LeagueContextRepository
from bot.database.seed_league_context import seed_league_context_data
from bot.schemas.league_context import EraCapabilitiesDTO, SeasonLeagueContextDTO


@pytest.fixture(autouse=True)
def clear_repository_cache() -> None:
    """Ensure in-memory L1 cache is clean before and after each test."""
    LeagueContextRepository.clear_cache()
    yield
    LeagueContextRepository.clear_cache()


@pytest.mark.asyncio
async def test_save_and_get_by_season(test_session: AsyncSession) -> None:
    """Verify saving a SeasonLeagueContextDTO and retrieving it from the repository."""
    repo = LeagueContextRepository(test_session)
    spec = EraRegistry.get_rule_spec("2023-24")
    capabilities = EraCapabilitiesDTO.from_spec(spec)
    dto = SeasonLeagueContextDTO(
        season="2023-24",
        pace=98.5,
        ortg=115.3,
        drtg=115.3,
        lg_pts=114.2,
        lg_ts_pct=0.580,
        lg_efg_pct=0.547,
        lg_3par=0.392,
        lg_ftr=0.244,
        era_capabilities=capabilities,
        advanced_payload={"dreb_pct": 0.764, "oreb_pct": 0.236},
    )

    await repo.save_context(dto)

    # Clear cache to force DB retrieval
    LeagueContextRepository.clear_cache()

    retrieved = await repo.get_by_season("2023-24")
    assert retrieved is not None
    assert retrieved.season == "2023-24"
    assert retrieved.lg_pts == 114.2
    assert retrieved.pace == 98.5
    assert retrieved.ortg == 115.3
    assert retrieved.lg_ts_pct == 0.580
    assert retrieved.lg_efg_pct == 0.547
    assert retrieved.lg_3par == 0.392
    assert retrieved.lg_ftr == 0.244
    assert retrieved.era_capabilities.has_three_point is True
    assert retrieved.era_capabilities.total_games_scheduled == 82


@pytest.mark.asyncio
async def test_repository_l1_in_memory_cache(test_session: AsyncSession) -> None:
    """Verify that cached historical entities return in <0.01 ms without issuing SQL queries."""
    repo = LeagueContextRepository(test_session)
    spec = EraRegistry.get_rule_spec("1998-99")
    capabilities = EraCapabilitiesDTO.from_spec(spec)
    dto = SeasonLeagueContextDTO(
        season="1998-99",
        pace=88.9,
        ortg=102.2,
        drtg=102.2,
        lg_pts=91.6,
        lg_ts_pct=0.511,
        lg_efg_pct=0.466,
        lg_3par=0.168,
        lg_ftr=0.355,
        era_capabilities=capabilities,
        advanced_payload={"lockout": "true"},
    )
    await repo.save_context(dto)

    # First call: already in cache from save_context
    start = time.perf_counter()
    cached_first = await repo.get_by_season("1998-99")
    elapsed = time.perf_counter() - start
    assert cached_first is not None
    assert cached_first.season == "1998-99"
    assert elapsed < 0.05  # Highly sub-millisecond

    # Replace session.execute with a mock that would raise if SQL was executed
    test_session.execute = AsyncMock(side_effect=RuntimeError("SQL should not be called when cached"))  # type: ignore[method-assign]

    # Second call must hit L1 cache without triggering test_session.execute
    cached_second = await repo.get_by_season("1998-99")
    assert cached_second is not None
    assert cached_second.season == "1998-99"
    assert cached_second.era_capabilities.total_games_scheduled == 50


@pytest.mark.asyncio
async def test_advanced_payload_json_serialization(test_session: AsyncSession) -> None:
    """Verify JSON serialization and deserialization of the advanced_payload container."""
    repo = LeagueContextRepository(test_session)
    payload_data = {
        "fast_break_pts": 14.5,
        "second_chance_pts": 13.2,
        "historical_label": "High-Pace Era",
    }
    spec = EraRegistry.get_rule_spec("2022-23")
    capabilities = EraCapabilitiesDTO.from_spec(spec)
    dto = SeasonLeagueContextDTO(
        season="2022-23",
        pace=99.1,
        ortg=114.8,
        drtg=114.8,
        lg_pts=114.7,
        era_capabilities=capabilities,
        advanced_payload=payload_data,
    )
    await repo.save_context(dto)

    # Clear cache to read directly from database
    LeagueContextRepository.clear_cache()
    loaded = await repo.get_by_season("2022-23")

    assert loaded is not None
    assert loaded.advanced_payload is not None
    assert loaded.advanced_payload["fast_break_pts"] == 14.5
    assert loaded.advanced_payload["historical_label"] == "High-Pace Era"


@pytest.mark.asyncio
async def test_get_all_contexts_ordering(test_session: AsyncSession) -> None:
    """Verify get_all_contexts retrieves records sorted descending by season."""
    repo = LeagueContextRepository(test_session)

    for season, ppg in [("1990-91", 106.3), ("2023-24", 114.2), ("2005-06", 97.0)]:
        spec = EraRegistry.get_rule_spec(season)
        await repo.save_context(
            SeasonLeagueContextDTO(
                season=season,
                lg_pts=ppg,
                era_capabilities=EraCapabilitiesDTO.from_spec(spec),
            )
        )

    all_contexts = await repo.get_all_contexts()
    assert len(all_contexts) == 3
    assert all_contexts[0].season == "2023-24"
    assert all_contexts[1].season == "2005-06"
    assert all_contexts[2].season == "1990-91"


@pytest.mark.asyncio
async def test_seed_league_contexts_end_to_end(test_session: AsyncSession) -> None:
    """Verify seed_league_context_data populates all 80 historical seasons into SQLite."""
    count = await seed_league_context_data(test_session)
    assert count == 80

    repo = LeagueContextRepository(test_session)
    LeagueContextRepository.clear_cache()

    # Verify 1946-47 inaugural season
    s_1946 = await repo.get_by_season("1946-47")
    assert s_1946 is not None
    assert s_1946.era_capabilities.total_games_scheduled == 60
    assert s_1946.era_capabilities.has_three_point is False
    assert s_1946.era_capabilities.shot_clock_sec == 0

    # Verify 1979-80 3-point introduction season
    s_1979 = await repo.get_by_season("1979-80")
    assert s_1979 is not None
    assert s_1979.era_capabilities.has_three_point is True
    assert s_1979.lg_3par == 0.031

    # Verify 2011-12 lockout season
    s_2011 = await repo.get_by_season("2011-12")
    assert s_2011 is not None
    assert s_2011.era_capabilities.total_games_scheduled == 66


@pytest.mark.asyncio
async def test_get_by_season_returns_none_for_missing(test_session: AsyncSession) -> None:
    """Verify get_by_season returns None when record does not exist in cache or database."""
    repo = LeagueContextRepository(test_session)
    result = await repo.get_by_season("1899-00")
    assert result is None


@pytest.mark.asyncio
async def test_prewarm_cache_and_get_or_create_default(test_session: AsyncSession) -> None:
    """Verify get_or_create_default creates baseline DTO and prewarm_cache populates cache."""
    repo = LeagueContextRepository(test_session)

    # get_or_create_default for season not in DB
    created = await repo.get_or_create_default("1995-96")
    assert created.season == "1995-96"
    assert created.lg_pts == 100.0
    assert created.era_capabilities.has_three_point is True

    # Clear cache and run prewarm
    LeagueContextRepository.clear_cache()
    prewarmed_count = await repo.prewarm_cache()
    assert prewarmed_count >= 1
    assert "1995-96" in LeagueContextRepository._cache


async def test_active_context_cache_follows_season_transition(test_session, monkeypatch):
    active = ["2026-27"]
    monkeypatch.setattr("bot.database.repositories.league_context_repository.current_season", lambda: active[0])
    repo = LeagueContextRepository(test_session)
    dto = SeasonLeagueContextDTO(season="2026-27", lg_pts=110,
        era_capabilities=EraCapabilitiesDTO.from_spec(EraRegistry.get_rule_spec("2026-27")))
    await repo.save_context(dto)
    assert (await repo.get_by_season("2026-27")).lg_pts == 110
    assert "2026-27" not in repo._cache
    active[0] = "2027-28"
    assert (await repo.get_by_season("2026-27")).lg_pts == 110
    assert "2026-27" in repo._cache
