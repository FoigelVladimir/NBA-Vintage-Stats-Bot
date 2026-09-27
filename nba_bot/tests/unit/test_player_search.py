"""Unit tests for PlayerSearchService fuzzy search logic and ranking."""
import pytest
from bot.services.player_search import PlayerSearchService
from bot.schemas.player import PlayerSearchResult


def test_search_curry(standalone_search_service: PlayerSearchService):
    """Verify 'Curry' query returns Stephen Curry as top result with is_active=True."""
    results = standalone_search_service.search("Curry", limit=5)
    assert len(results) > 0
    top_result = results[0]
    assert top_result["id"] == 201939
    assert top_result["full_name"] == "Stephen Curry"
    assert top_result["is_active"] is True


def test_search_lebron_cyrillic(standalone_search_service: PlayerSearchService):
    """Verify 'Леброн' query matches LeBron James with is_active=True."""
    results = standalone_search_service.search("Леброн", limit=5)
    assert len(results) > 0
    top_result = results[0]
    assert top_result["id"] == 2544
    assert top_result["full_name"] == "LeBron James"
    assert top_result["is_active"] is True


def test_search_jordan(standalone_search_service: PlayerSearchService):
    """Verify 'Jordan' query returns Michael Jordan with is_active=False."""
    results = standalone_search_service.search("Jordan", limit=5)
    assert len(results) > 0
    top_result = results[0]
    assert top_result["id"] == 893
    assert top_result["full_name"] == "Michael Jordan"
    assert top_result["is_active"] is False


def test_search_limit(standalone_search_service: PlayerSearchService):
    """Verify limit parameter restricts output count."""
    results = standalone_search_service.search("Curry", limit=2)
    assert len(results) == 2


def test_search_empty_and_whitespace(standalone_search_service: PlayerSearchService):
    """Verify empty or whitespace-only queries return empty list."""
    assert standalone_search_service.search("") == []
    assert standalone_search_service.search("   ") == []


def test_search_nonsense_query(standalone_search_service: PlayerSearchService):
    """Verify query with no relevant matches returns empty list."""
    results = standalone_search_service.search("zzzzxyzqwerty987654321", limit=5)
    assert results == []


def test_search_dtos(standalone_search_service: PlayerSearchService):
    """Verify search_dtos returns validated PlayerSearchResult Pydantic instances."""
    results = standalone_search_service.search_dtos("Luka Doncic", limit=3)
    assert len(results) >= 1
    dto = results[0]
    assert isinstance(dto, PlayerSearchResult)
    assert dto.id == 1629029
    assert dto.full_name == "Luka Doncic"
    assert dto.is_active is True


def test_empty_service_search():
    """Verify search on an uninitialized service returns empty list gracefully."""
    empty_service = PlayerSearchService()
    assert empty_service.search("Curry") == []
