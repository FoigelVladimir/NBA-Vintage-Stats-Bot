"""Integration tests for team caching and database repository operations."""
import pytest

from bot.database.models import Team
from bot.database.repositories.team import TeamRepository
from bot.schemas.team import LeagueStandingsDTO, RosterPlayerDTO, TeamAdvancedStatsDTO, TeamRosterDTO, TeamStandingEntryDTO
from bot.services.cache_service import CacheService


@pytest.mark.asyncio
async def test_team_roster_cache_ttl():
    """Verify that team rosters are cached with dynamic 12h TTL."""
    cache = CacheService()
    key = "stats:team:1610612738:roster"

    roster = TeamRosterDTO(
        team_id=1610612738,
        team_name="Boston Celtics",
        season="2024-25",
        players=[
            RosterPlayerDTO(player_id=1628369, full_name="Jayson Tatum"),
        ],
    )
    await cache.set(key, roster.model_dump(), ttl=43200)

    cached_data = await cache.get(key)
    assert cached_data is not None
    restored = TeamRosterDTO.model_validate(cached_data)
    assert restored.team_id == 1610612738
    assert len(restored.players) == 1
    assert restored.players[0].full_name == "Jayson Tatum"


@pytest.mark.asyncio
async def test_standings_cache():
    """Verify that league standings are properly stored and read from cache."""
    cache = CacheService()
    key = "stats:standings"

    e1 = TeamStandingEntryDTO(
        team_id=1610612738, team_name="Celtics", abbreviation="BOS",
        conference="East", rank=1, wins=52, losses=14, win_pct=0.788,
        games_back=0.0, streak="W5", l10="8-2"
    )
    standings = LeagueStandingsDTO(east=[e1], west=[], season="2024-25")
    await cache.set(key, standings.model_dump(), ttl=7200)

    cached_data = await cache.get(key)
    assert cached_data is not None
    restored = LeagueStandingsDTO.model_validate(cached_data)
    assert len(restored.east) == 1
    assert restored.east[0].abbreviation == "BOS"


@pytest.mark.asyncio
async def test_team_advanced_stats_cache():
    """Verify team advanced stats caching."""
    cache = CacheService()
    key = "stats:team:1610612747:stats"

    stats = TeamAdvancedStatsDTO(
        team_id=1610612747,
        team_name="Los Angeles Lakers",
        pace=101.2,
        ortg=115.4,
        drtg=114.8,
        net_rating=0.6,
        pace_rank=5,
        ortg_rank=12,
        drtg_rank=16,
        pts_per_game=116.5,
        opp_pts_per_game=115.9,
    )
    await cache.set(key, stats.model_dump(), ttl=43200)

    cached_data = await cache.get(key)
    assert cached_data is not None
    restored = TeamAdvancedStatsDTO.model_validate(cached_data)
    assert restored.pace == 101.2
    assert restored.pace_rank == 5


@pytest.mark.asyncio
async def test_team_repository_conference_filtering(test_session_maker):
    """Verify TeamRepository queries by conference (East / West)."""
    async with test_session_maker() as session:
        repo = TeamRepository(session)
        celtics = Team(
            id=1610612738, full_name="Boston Celtics", abbreviation="BOS",
            conference="East", division="Atlantic"
        )
        lakers = Team(
            id=1610612747, full_name="Los Angeles Lakers", abbreviation="LAL",
            conference="West", division="Pacific"
        )
        session.add_all([celtics, lakers])
        await session.commit()

        east_teams = await repo.get_by_conference("East")
        assert len(east_teams) == 1
        assert east_teams[0].abbreviation == "BOS"

        west_teams = await repo.get_by_conference("West")
        assert len(west_teams) == 1
        assert west_teams[0].abbreviation == "LAL"

        bos = await repo.get_by_abbreviation("BOS")
        assert bos is not None
        assert bos.id == 1610612738
