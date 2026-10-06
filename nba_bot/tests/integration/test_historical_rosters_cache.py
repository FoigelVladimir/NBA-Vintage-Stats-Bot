"""Integration tests for Historical Rosters parameterization, two-tier caching, and lineage resolution (Sprint 6.3)."""
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, patch
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.database.base import Base
from bot.database.repositories.season_roster import SeasonRosterRepository

from bot.schemas.team import TeamRosterDTO
from bot.services.cache_service import CacheService
from bot.services.nba_api_adapter import NBAApiAdapter, TTL_DYNAMIC, TTL_STATIC


@pytest_asyncio.fixture
async def clean_cache():
    """Ensure a fresh in-memory cache for each test."""
    cache = CacheService()
    await cache.clear()
    return cache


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
async def test_historical_roster_permanent_caching_ttl_none(clean_cache):
    """Verify that historical rosters (completed seasons) are cached permanently (ttl=None)."""
    adapter = NBAApiAdapter(cache_service=clean_cache)
    payload_96 = _mock_common_roster_payload(team_id=1610612760, player_name="Gary Payton", player_id=893)

    cache_key = "stats:team:1610612760:roster:1995-96"

    with patch.object(adapter, "_execute_with_resilience", new_callable=AsyncMock) as mock_resilience:
        mock_resilience.return_value = payload_96

        # Spy on cache.set to verify TTL parameter
        with patch.object(clean_cache, "set", wraps=clean_cache.set) as mock_cache_set:
            roster = await adapter.get_team_roster(team_id=1610612760, season="1995-96")

            assert len(roster.players) == 1
            assert roster.players[0].full_name == "Gary Payton"
            # Era resolution: Seattle SuperSonics (SEA), not OKC!
            assert roster.team_name == "Seattle SuperSonics"
            assert roster.team_abbreviation == "SEA"

            # Verify permanent TTL = None
            mock_cache_set.assert_called_once()
            args, kwargs = mock_cache_set.call_args
            assert args[0] == cache_key
            assert kwargs.get("ttl") is None

        # Verify second call is served from cache without calling API
        mock_resilience.reset_mock()
        cached_roster = await adapter.get_team_roster(team_id=1610612760, season="1995-96")
        assert cached_roster.team_name == "Seattle SuperSonics"
        assert len(cached_roster.players) == 1
        mock_resilience.assert_not_called()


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
async def test_roster_cache_isolation_across_different_seasons(clean_cache):
    """Verify separate cache keys and franchise identities for different eras of same franchise."""
    adapter = NBAApiAdapter(cache_service=clean_cache)

    sonics_payload = _mock_common_roster_payload(1610612760, "Shawn Kemp", 431)
    thunder_payload = _mock_common_roster_payload(1610612760, "Kevin Durant", 201142, season="2013-14")

    with patch.object(adapter, "_execute_with_resilience", new_callable=AsyncMock) as mock_resilience:
        mock_resilience.side_effect = [sonics_payload, thunder_payload]

        roster_96 = await adapter.get_team_roster(team_id=1610612760, season="1995-96")
        roster_14 = await adapter.get_team_roster(team_id=1610612760, season="2013-14")

        # Key 1: 1995-96 -> Seattle SuperSonics
        assert roster_96.team_name == "Seattle SuperSonics"
        assert roster_96.team_abbreviation == "SEA"
        assert roster_96.players[0].full_name == "Shawn Kemp"

        # Key 2: 2013-14 -> Oklahoma City Thunder
        assert roster_14.team_name == "Oklahoma City Thunder"
        assert roster_14.team_abbreviation == "OKC"
        assert roster_14.players[0].full_name == "Kevin Durant"

        # Check raw cache keys exist independently
        cache_sonics = await clean_cache.get("stats:team:1610612760:roster:1995-96")
        cache_thunder = await clean_cache.get("stats:team:1610612760:roster:2013-14")
        assert cache_sonics is not None
        assert cache_thunder is not None
        assert cache_sonics["team_name"] == "Seattle SuperSonics"
        assert cache_thunder["team_name"] == "Oklahoma City Thunder"


@pytest.mark.asyncio
async def test_historical_roster_relocations_lineage_resolution(clean_cache):
    """Verify lineage resolution for Vancouver Grizzlies and New Jersey Nets."""
    adapter = NBAApiAdapter(cache_service=clean_cache)

    van_payload = _mock_common_roster_payload(1610612763, "Shareef Abdur-Rahim", 952, season="1998-99")
    njn_payload = _mock_common_roster_payload(1610612751, "Jason Kidd", 467, season="2002-03")

    with patch.object(adapter, "_execute_with_resilience", new_callable=AsyncMock) as mock_resilience:
        mock_resilience.side_effect = [van_payload, njn_payload]

        roster_van = await adapter.get_team_roster(team_id=1610612763, season="1998-99")
        assert roster_van.team_name == "Vancouver Grizzlies"
        assert roster_van.team_abbreviation == "VAN"

        roster_njn = await adapter.get_team_roster(team_id=1610612751, season="2002-03")
        assert roster_njn.team_name == "New Jersey Nets"
        assert roster_njn.team_abbreviation == "NJN"


@pytest.mark.asyncio
async def test_historical_roster_empty_result_set_handling(clean_cache):
    """Verify safe fallback when NBA API returns empty roster result set."""
    adapter = NBAApiAdapter(cache_service=clean_cache)
    empty_payload = {"resultSets": [{"name": "CommonTeamRoster", "headers": [], "rowSet": []}]}

    with patch.object(adapter, "_execute_with_resilience", new_callable=AsyncMock) as mock_resilience:
        mock_resilience.return_value = empty_payload

        roster = await adapter.get_team_roster(team_id=1610612760, season="1995-96")
        assert isinstance(roster, TeamRosterDTO)
        assert len(roster.players) == 0
        assert roster.team_name == "Seattle SuperSonics"
        assert roster.team_abbreviation == "SEA"


@pytest.mark.asyncio
async def test_historical_roster_parameter_passed_to_endpoint(clean_cache):
    """Verify that Season parameter is forwarded to commonteamroster.CommonTeamRoster."""
    adapter = NBAApiAdapter(cache_service=clean_cache)

    with patch("bot.services.nba_api_adapter.commonteamroster.CommonTeamRoster") as mock_ctr:
        mock_instance = mock_ctr.return_value
        mock_instance.get_dict.return_value = _mock_common_roster_payload(1610612741, "Michael Jordan", 893)

        await adapter.get_team_roster(team_id=1610612741, season="1995-96")

        mock_ctr.assert_called_once()
        _, kwargs = mock_ctr.call_args
        assert kwargs.get("team_id") == 1610612741
        assert kwargs.get("season") == "1995-96"
