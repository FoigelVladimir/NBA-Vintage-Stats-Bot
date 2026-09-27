"""Integration tests for Sprint 5.2:
- Game log cache key partitioning (Regular Season vs Playoffs)
- Comparison payload assembly via OfficialAnalyticsService
- Proper advantage indicators and AI Lab extension stub
"""
import pytest
from unittest.mock import AsyncMock

from bot.schemas.compare import HeadToHeadCompareDTO
from bot.services.cache_service import CacheService
from bot.services.nba_api_adapter import NBAApiAdapter
from bot.services.official_analytics_service import OfficialAnalyticsService
from tests.conftest import MockStatsProvider


@pytest.mark.asyncio
async def test_game_log_caching_partitioning_regular_vs_playoffs():
    """Verify that Game Log cache keys are strictly partitioned between regular season and playoffs."""
    cache = CacheService()
    await cache.clear()

    adapter = NBAApiAdapter(cache_service=cache)
    player_id = 2544

    # Build keys according to adapter pattern: stats:{player_id}:gamelog:{regular|playoffs}
    key_reg = cache.build_key(player_id, "gamelog", "regular")
    key_po = cache.build_key(player_id, "gamelog", "playoffs")

    assert key_reg != key_po
    assert "regular" in key_reg
    assert "playoffs" in key_po

    # Set mock cache contents
    await cache.set(key_reg, [{"game_date": "2024-03-01", "matchup": "LAL vs DEN", "wl": "W", "min": 35, "pts": 25, "reb": 8, "ast": 9, "stl": 1, "blk": 1, "fg_pct": 0.52, "season_type": "Regular Season", "game_badge": "🏀 РЕГ"}])
    await cache.set(key_po, [{"game_date": "2024-05-01", "matchup": "LAL @ DEN", "wl": "L", "min": 40, "pts": 30, "reb": 10, "ast": 11, "stl": 2, "blk": 1, "fg_pct": 0.55, "season_type": "Playoffs", "game_badge": "🏆 ПО"}])

    reg_entries = await adapter.get_game_log(player_id, season_type="Regular Season")
    po_entries = await adapter.get_game_log(player_id, season_type="Playoffs")

    assert len(reg_entries) == 1
    assert reg_entries[0].game_badge == "🏀 РЕГ"
    assert reg_entries[0].pts == 25

    assert len(po_entries) == 1
    assert po_entries[0].game_badge == "🏆 ПО"
    assert po_entries[0].pts == 30


@pytest.mark.asyncio
async def test_official_analytics_service_build_compare_payload():
    """Verify OfficialAnalyticsService builds HeadToHeadCompareDTO with parallel retrieval."""
    mock_provider = MockStatsProvider()
    service = OfficialAnalyticsService(stats_provider=mock_provider)

    # Curry (201939) vs Doncic (1629029)
    dto: HeadToHeadCompareDTO = await service.build_compare_payload(201939, 1629029)

    assert dto.player_1.player_name == "Stephen Curry"
    assert dto.player_1.team_abbreviation == "GSW"
    assert dto.player_1.pts == 26.4
    assert dto.player_1.tov == 2.2
    assert dto.player_1.official_metrics.true_shooting_pct > 0.0

    assert dto.player_2.player_name == "Luka Doncic"
    assert dto.player_2.team_abbreviation == "DAL"
    assert dto.player_2.pts == 33.9
    assert dto.player_2.tov == 3.1

    # Verify AI Lab stub payload
    assert dto.llm_ai_verdict is not None
    assert dto.llm_ai_verdict.is_ai_available is False
    assert "AI LAB" in dto.llm_ai_verdict.ai_tactical_summary
    assert "Спринте 6" in dto.llm_ai_verdict.ai_tactical_summary
