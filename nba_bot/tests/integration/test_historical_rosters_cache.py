"""Integration tests for Historical Rosters parameterization, two-tier caching, and lineage resolution (Sprint 6.3)."""
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, patch
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.database.base import Base
from bot.database.repositories.season_roster import SeasonRosterRepository

from datetime import datetime, timezone
from bot.schemas.team import TeamRosterDTO, TeamRosterSnapshotDTO, RosterPlayerDTO
from bot.services.cache_service import CacheService
from bot.services.nba_api_adapter import NBAApiAdapter, TTL_DYNAMIC, TTL_STATIC


@pytest_asyncio.fixture
async def clean_cache():
    """Ensure a fresh in-memory cache for each test."""
    cache = CacheService()
    await cache.clear()
    return cache



@pytest_asyncio.fixture
async def historical_store(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr("bot.database.session.get_session", lambda: maker())

    async def save(team_id, season, name, abbreviation, player_name, player_id):
        date = datetime(int(season[:4]) + 1, 6, 1, tzinfo=timezone.utc)
        async with maker() as session:
            await SeasonRosterRepository(session).save_snapshot(TeamRosterSnapshotDTO(
                team_id=team_id, team_name=name, team_tri=abbreviation, season=season,
                season_type="Regular Season", as_of=date, fetched_at=date,
                source="test_explicit_roster", source_version="v1", coverage_status="partial",
                players=[RosterPlayerDTO(player_id=player_id, full_name=player_name)]))
    try:
        yield save
    finally:
        await engine.dispose()

def _mock_common_roster_payload(team_id: int, player_name: str = "Player 1", player_id: int = 101, season: str = "1995-96"):
    return {
        "resultSets": [
            {
                "name": "CommonTeamRoster",
                "headers": [
                    "TeamID", "SEASON", "LeagueID", "PLAYER", "NICKNAME", "PLAYER_SLUG",
                    "NUM", "POSITION", "HEIGHT", "WEIGHT", "BIRTH_DATE", "AGE",
                    "EXP", "SCHOOL", "PLAYER_ID", "HOW_ACQUIRED",
                ],
                "rowSet": [
                    [
                        team_id, season, "00", player_name, player_name, "slug",
                        "23", "G-F", "6-6", "216", "FEB 17, 1963", 33.0,
                        "10", "North Carolina", player_id, None,
                    ]
                ],
            }
        ]
    }


@pytest.mark.asyncio
async def test_historical_roster_permanent_caching_ttl_none(clean_cache, historical_store):
    """A dated saved roster survives cache loss without refreshing the historical API."""
    await historical_store(1610612760, "1995-96", "Seattle SuperSonics", "SEA", "Gary Payton", 56)
    adapter = NBAApiAdapter(cache_service=clean_cache)
    with patch.object(adapter, "_execute_with_resilience", new_callable=AsyncMock) as api:
        first = await adapter.get_team_roster(1610612760, "1995-96")
        await clean_cache.clear()
        second = await adapter.get_team_roster(1610612760, "1995-96")
    assert first.players == second.players
    assert second.players[0].player_id == 56
    assert second.team_name == "Seattle SuperSonics"
    assert second.source == "local_snapshot"
    api.assert_not_awaited()


@pytest.mark.asyncio
async def test_active_season_roster_dynamic_caching_ttl_12h(clean_cache):
    """Verify that active season roster retains dynamic 12-hour TTL."""
    adapter = NBAApiAdapter(cache_service=clean_cache)
    payload_current = _mock_common_roster_payload(team_id=1610612741, player_name="Coby White", player_id=1629632, season="2026-27")

    cache_key = "stats:team:1610612741:roster"

    with patch.object(adapter, "_execute_with_resilience", new_callable=AsyncMock) as mock_resilience:
        mock_resilience.return_value = payload_current

        with patch.object(clean_cache, "set", wraps=clean_cache.set) as mock_cache_set:
            # When season is None -> active season "2026-27"
            roster = await adapter.get_team_roster(team_id=1610612741, season=None)
            assert roster.team_name == "Chicago Bulls"

            mock_cache_set.assert_called_once()
            args, kwargs = mock_cache_set.call_args
            assert args[0] == cache_key
            assert kwargs.get("ttl") == TTL_DYNAMIC  # 43200 (12 hours)


@pytest.mark.asyncio
async def test_current_roster_survives_cache_loss_and_empty_api(clean_cache):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        maker = async_sessionmaker(engine, expire_on_commit=False)

        def isolated_session():
            return maker()

        payload = _mock_common_roster_payload(1610612741, "Coby White", 1629632, "2026-27")
        with patch("bot.database.session.get_session", isolated_session):
            adapter = NBAApiAdapter(cache_service=clean_cache)
            with patch.object(adapter, "_execute_with_resilience", new_callable=AsyncMock, return_value=payload):
                fresh = await adapter.get_team_roster(1610612741)
            assert fresh.data_available and fresh.players[0].player_id == 1629632
            async with maker() as session:
                saved = await SeasonRosterRepository(session).get_latest_snapshot(1610612741, "2026-27")
                assert saved is not None and saved.players[0].player_id == 1629632

            await clean_cache.clear()
            restarted = NBAApiAdapter(cache_service=clean_cache)
            with patch.object(restarted, "_execute_with_resilience", new_callable=AsyncMock,
                              side_effect=TimeoutError("offline")):
                fallback = await restarted.get_team_roster(1610612741)
            assert fallback.source == "local_snapshot" and fallback.is_stale
            assert fallback.fetched_at == saved.as_of
            assert fallback.players[0].player_id == 1629632

            with patch.object(restarted, "_execute_with_resilience", new_callable=AsyncMock,
                              return_value={"resultSets": [{"name": "CommonTeamRoster",
                                "headers": ["PLAYER_ID", "PLAYER"], "rowSet": []}]}):
                empty = await restarted.get_team_roster(1610612741)
            assert empty.source == "local_snapshot"
            async with maker() as session:
                latest = await SeasonRosterRepository(session).get_latest_snapshot(1610612741, "2026-27")
                assert latest.as_of == saved.as_of
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_roster_cache_isolation_across_different_seasons(clean_cache, historical_store):
    await historical_store(1610612760, "1995-96", "Seattle SuperSonics", "SEA", "Shawn Kemp", 431)
    await historical_store(1610612760, "2013-14", "Oklahoma City Thunder", "OKC", "Kevin Durant", 201142)
    adapter = NBAApiAdapter(cache_service=clean_cache)
    with patch.object(adapter, "_execute_with_resilience", new_callable=AsyncMock) as api:
        sonics = await adapter.get_team_roster(1610612760, "1995-96")
        thunder = await adapter.get_team_roster(1610612760, "2013-14")
    assert (sonics.team_abbreviation, sonics.players[0].player_id) == ("SEA", 431)
    assert (thunder.team_abbreviation, thunder.players[0].player_id) == ("OKC", 201142)
    api.assert_not_awaited()


@pytest.mark.asyncio
async def test_historical_roster_relocations_lineage_resolution(clean_cache, historical_store):
    await historical_store(1610612763, "1998-99", "Vancouver Grizzlies", "VAN", "Shareef Abdur-Rahim", 949)
    await historical_store(1610612751, "2002-03", "New Jersey Nets", "NJN", "Jason Kidd", 467)
    adapter = NBAApiAdapter(cache_service=clean_cache)
    with patch.object(adapter, "_execute_with_resilience", new_callable=AsyncMock) as api:
        van = await adapter.get_team_roster(1610612763, "1998-99")
        nets = await adapter.get_team_roster(1610612751, "2002-03")
    assert (van.team_name, van.team_abbreviation) == ("Vancouver Grizzlies", "VAN")
    assert (nets.team_name, nets.team_abbreviation) == ("New Jersey Nets", "NJN")
    api.assert_not_awaited()


@pytest.mark.asyncio
async def test_historical_roster_empty_result_set_handling(clean_cache, historical_store):
    """Missing archive observation is unknown, rather than a fabricated empty roster."""
    adapter = NBAApiAdapter(cache_service=clean_cache)
    with patch.object(adapter, "_execute_with_resilience", new_callable=AsyncMock) as api:
        roster = await adapter.get_team_roster(1610612760, "1995-96")
    assert roster is None
    api.assert_not_awaited()


@pytest.mark.asyncio
async def test_historical_roster_parameter_passed_to_endpoint(clean_cache, historical_store):
    """Historical requests never reach CommonTeamRoster."""
    adapter = NBAApiAdapter(cache_service=clean_cache)
    with patch("bot.services.nba_api_adapter.commonteamroster.CommonTeamRoster") as endpoint:
        assert await adapter.get_team_roster(1610612741, "1995-96") is None
        endpoint.assert_not_called()
