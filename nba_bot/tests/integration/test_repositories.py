"""Integration tests for database repositories using SQLite in-memory engine."""
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.team import TeamRepository
from bot.services.player_search import PlayerSearchService
from tests.conftest import SAMPLE_PLAYERS_DATA, SAMPLE_TEAMS_DATA


@pytest.mark.asyncio
async def test_player_repository_crud(test_session: AsyncSession):
    """Test PlayerRepository bulk_upsert, get_by_id, count, and queries."""
    repo = PlayerRepository(test_session)

    # Initial state
    assert await repo.count() == 0

    # Bulk upsert
    saved = await repo.bulk_upsert(SAMPLE_PLAYERS_DATA)
    assert saved == len(SAMPLE_PLAYERS_DATA)
    assert await repo.count() == len(SAMPLE_PLAYERS_DATA)

    # Get by ID
    curry = await repo.get_by_id(201939)
    assert curry is not None
    assert curry.full_name == "Stephen Curry"
    assert curry.is_active is True

    # Get by name
    lebron = await repo.get_by_name("LeBron James")
    assert lebron is not None
    assert lebron.id == 2544

    # Active players filtering
    active_players = await repo.get_active_players()
    active_ids = {p.id for p in active_players}
    assert 201939 in active_ids  # Stephen Curry
    assert 2544 in active_ids    # LeBron James
    assert 893 not in active_ids # Michael Jordan is inactive


@pytest.mark.asyncio
async def test_team_repository_crud(test_session: AsyncSession):
    """Test TeamRepository bulk_upsert, get_by_abbreviation, and conference filtering."""
    repo = TeamRepository(test_session)

    # Bulk upsert
    saved = await repo.bulk_upsert(SAMPLE_TEAMS_DATA)
    assert saved == len(SAMPLE_TEAMS_DATA)
    assert await repo.count() == len(SAMPLE_TEAMS_DATA)

    # Get by abbreviation
    lal = await repo.get_by_abbreviation("LAL")
    assert lal is not None
    assert lal.full_name == "Los Angeles Lakers"
    assert lal.conference == "West"

    # Conference filtering
    west_teams = await repo.get_by_conference("West")
    assert len(west_teams) == 2  # LAL and GSW

    east_teams = await repo.get_by_conference("East")
    assert len(east_teams) == 1  # BOS


@pytest.mark.asyncio
async def test_search_service_integration_with_repository(test_session: AsyncSession):
    """Test loading players into PlayerSearchService directly from repository."""
    player_repo = PlayerRepository(test_session)
    await player_repo.bulk_upsert(SAMPLE_PLAYERS_DATA)

    service = PlayerSearchService()
    count = await service.load_from_repository(player_repo)
    assert count == len(SAMPLE_PLAYERS_DATA)

    # Execute search against freshly loaded repo data
    results = service.search("Curry", limit=5)
    assert results[0]["full_name"] == "Stephen Curry"
