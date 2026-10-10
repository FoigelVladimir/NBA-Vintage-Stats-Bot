"""Integration tests for Box Score adaptive cache TTL and key isolation."""
import pytest

from bot.schemas.scoreboard import GameBoxScoreDTO, TeamBoxScoreDTO
from bot.services.cache_service import CacheService, calculate_boxscore_ttl


def _make_game_box(game_id: str, status: str) -> GameBoxScoreDTO:
    """Helper to instantiate test GameBoxScoreDTO with specified status."""
    return GameBoxScoreDTO(
        game_id=game_id,
        game_date="2026-10-24",
        status=status,
        home_team=TeamBoxScoreDTO(
            game_id=game_id, team_id=1, team_name="Home", team_tri="HOM", is_home=True, total_score=100
        ),
        away_team=TeamBoxScoreDTO(
            game_id=game_id, team_id=2, team_name="Away", team_tri="AWY", is_home=False, total_score=95
        ),
    )


def test_boxscore_cache_ttl_live_is_60_seconds():
    """Verify LIVE box scores use background cadence of 60 seconds."""
    box = _make_game_box("01", "live")
    assert calculate_boxscore_ttl(box) == 60


def test_boxscore_cache_ttl_scheduled_is_30_seconds():
    """A pregame empty response must not mask the start of a game for 15 minutes."""
    box = _make_game_box("02", "scheduled")
    assert calculate_boxscore_ttl(box) == 30


def test_boxscore_cache_ttl_final_is_12_hours():
    """Verify FINAL completed box scores with stats use 43200 seconds (12 hours) TTL."""
    box = _make_game_box("03", "final")
    assert calculate_boxscore_ttl(box) == 43200


def test_boxscore_cache_ttl_final_empty_is_120_seconds():
    """Verify FINAL box scores with empty stats use emergency 120 seconds TTL."""
    empty_box = GameBoxScoreDTO(
        game_id="04",
        game_date="2026-10-24",
        status="final",
        home_team=TeamBoxScoreDTO(
            game_id="04", team_id=1, team_name="Home", team_tri="HOM", is_home=True, total_score=0
        ),
        away_team=TeamBoxScoreDTO(
            game_id="04", team_id=2, team_name="Away", team_tri="AWY", is_home=False, total_score=0
        ),
    )
    assert calculate_boxscore_ttl(empty_box) == 120



@pytest.mark.asyncio
async def test_boxscore_cache_key_isolation_and_retrieval():
    """Verify CacheService isolates distinct game IDs under stats:game:{game_id}:boxscore."""
    cache = CacheService()
    box_1 = _make_game_box("0022400101", "live")
    box_2 = _make_game_box("0022400102", "final")

    key_1 = f"stats:game:{box_1.game_id}:boxscore"
    key_2 = f"stats:game:{box_2.game_id}:boxscore"

    await cache.set(key_1, box_1, ttl=calculate_boxscore_ttl(box_1))
    await cache.set(key_2, box_2, ttl=calculate_boxscore_ttl(box_2))

    res_1 = await cache.get(key_1)
    res_2 = await cache.get(key_2)

    assert res_1 is not None
    assert res_2 is not None
    assert res_1.game_id == "0022400101"
    assert res_1.status == "live"
    assert res_2.game_id == "0022400102"
    assert res_2.status == "final"

    # Verify missing key returns None
    assert await cache.get("stats:game:0022400999:boxscore") is None
