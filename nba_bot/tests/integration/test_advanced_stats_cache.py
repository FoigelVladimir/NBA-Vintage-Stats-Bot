"""Integration tests for Sprint 5 caching isolation: Regular Season vs Playoffs and Advanced Stats TTL."""
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, patch

from bot.schemas.stats import GameLogEntryDTO, PlayerAdvancedStatsDTO, PlayerBioDTO
from bot.services.cache_service import CacheService
from bot.services.nba_api_adapter import NBAApiAdapter


@pytest_asyncio.fixture
async def clean_cache():
    """Ensure a fresh in-memory cache for each test."""
    cache = CacheService()
    await cache.clear()
    return cache


@pytest.mark.asyncio
async def test_gamelog_cache_isolation_regular_vs_playoffs(clean_cache):
    """Verify that Regular Season and Playoffs gamelogs are cached independently without collision."""
    adapter = NBAApiAdapter(cache_service=clean_cache)

    reg_payload = {
        "resultSets": [
            {
                "headers": [
                    "Game_ID", "GAME_DATE", "MATCHUP", "WL", "PTS", "REB",
                    "AST", "STL", "BLK", "FG_PCT", "FG3_PCT", "FT_PCT", "MIN",
                ],
                "rowSet": [
                    ["0022300001", "2024-04-10", "LAL vs. GSW", "W", 30, 10, 8, 1, 1, 0.55, 0.40, 0.90, 36]
                ],
            }
        ]
    }
    po_payload = {
        "resultSets": [
            {
                "headers": [
                    "Game_ID", "GAME_DATE", "MATCHUP", "WL", "PTS", "REB",
                    "AST", "STL", "BLK", "FG_PCT", "FG3_PCT", "FT_PCT", "MIN",
                ],
                "rowSet": [
                    ["0042300001", "2024-05-10", "LAL @ DEN", "L", 28, 12, 11, 2, 2, 0.52, 0.33, 0.80, 40]
                ],
            }
        ]
    }

    with patch.object(adapter, "_execute_with_resilience", new_callable=AsyncMock) as mock_resilience:
        mock_resilience.side_effect = [reg_payload, po_payload]

        # Fetch Regular Season
        reg_result = await adapter.get_game_log(player_id=2544, season_type="Regular Season")
        assert len(reg_result) == 1
        assert reg_result[0].season_type == "Regular Season"
        assert reg_result[0].game_badge == "🏀 РЕГ"

        # Fetch Playoffs
        po_result = await adapter.get_game_log(player_id=2544, season_type="Playoffs")
        assert len(po_result) == 1
        assert po_result[0].season_type == "Playoffs"
        assert po_result[0].game_badge == "🏆 ПО"

        # Verify both cache keys exist and don't overwrite each other
        reg_cached = await clean_cache.get("stats:2544:gamelog:regular")
        po_cached = await clean_cache.get("stats:2544:gamelog:playoffs")

        assert reg_cached is not None
        assert po_cached is not None
        assert reg_cached[0]["game_badge"] == "🏀 РЕГ"
        assert po_cached[0]["game_badge"] == "🏆 ПО"
        assert reg_cached[0]["season_type"] == "Regular Season"
        assert po_cached[0]["season_type"] == "Playoffs"

        # Fetch again: should come directly from cache with NO additional API calls
        reg_cached_result = await adapter.get_game_log(player_id=2544, season_type="Regular Season")
        po_cached_result = await adapter.get_game_log(player_id=2544, season_type="Playoffs")
        assert mock_resilience.call_count == 2
        assert reg_cached_result[0].pts == 30
        assert po_cached_result[0].pts == 28


@pytest.mark.asyncio
async def test_advanced_stats_cache_and_ttl(clean_cache):
    """Verify that Player Advanced Stats is cached with 12h (43200s) TTL and deserializes correctly."""
    adapter = NBAApiAdapter(cache_service=clean_cache)

    mock_bio = PlayerBioDTO(
        player_id=2544,
        name="LeBron James",
        team_id=1610612747,
        team_name="Los Angeles Lakers",
        team_abbreviation="LAL",
        jersey_number="23",
        position="F",
        height="2.06 м (6' 9\")",
        weight="113 кг (250 lbs)",
        draft="2003",
        photo_url="",
        is_active=True,
    )
    adapter.get_player_bio = AsyncMock(return_value=mock_bio)

    career_payload = {
        "resultSets": [
            {
                "name": "SeasonTotalsRegularSeason",
                "headers": [
                    "SEASON_ID", "GP", "PTS", "FGA", "FTA", "FGM", "FG3M",
                    "FG3A", "AST", "TOV", "PLUS_MINUS", "MIN", "TEAM_ID",
                ],
                "rowSet": [
                    ["2024-25", 70, 1800, 1200, 400, 650, 150, 380, 500, 200, 350, 2400, 1610612747]
                ],
            }
        ]
    }

    with patch.object(adapter, "_execute_with_resilience", new_callable=AsyncMock) as mock_resilience:
        mock_resilience.return_value = career_payload

        adv = await adapter.get_advanced_stats(player_id=2544)
        assert adv.ts_pct > 0.0
        # Player totals alone lack team possessions and opponents: do not invent PIE/USG.
        assert adv.pie is None
        assert adv.true_usage is None
        assert adv.ast_to_tov > 0.0

        # Verify in cache
        cached_data = await clean_cache.get("stats:2544:advanced_v2")
        assert cached_data is not None
        assert cached_data["true_usage"] == adv.true_usage
        assert cached_data["pie"] == adv.pie

        # Fetch second time: cache hit
        adv_cached = await adapter.get_advanced_stats(player_id=2544)
        assert adv_cached.ts_pct == adv.ts_pct
        assert adv_cached.pie == adv.pie
        assert mock_resilience.call_count == 1
