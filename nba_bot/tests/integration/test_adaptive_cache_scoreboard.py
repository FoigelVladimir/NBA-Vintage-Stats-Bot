"""Integration tests for dynamic adaptive TTL caching of daily scoreboard."""
import pytest
from bot.schemas.scoreboard import GameScoreEntryDTO, GameStatus, ScoreboardDTO
from bot.services.cache_service import CacheService, calculate_scoreboard_ttl


def test_calculate_scoreboard_ttl_live_games():
    """Verify TTL is 45 seconds when at least one game is LIVE."""
    games = [
        GameScoreEntryDTO(
            game_id="01",
            home_team_id=1, home_team_name="H1", home_team_tri="H1",
            away_team_id=2, away_team_name="A1", away_team_tri="A1",
            status=GameStatus.LIVE,
            game_clock="Q3 04:12",
        ),
        GameScoreEntryDTO(
            game_id="02",
            home_team_id=3, home_team_name="H2", home_team_tri="H2",
            away_team_id=4, away_team_name="A2", away_team_tri="A2",
            status=GameStatus.FINAL,
        ),
    ]
    sb = ScoreboardDTO(date_str="2026-10-24", games=games)
    assert calculate_scoreboard_ttl(sb) == 45


def test_calculate_scoreboard_ttl_all_final():
    """Verify TTL is 43200 seconds (12h) when all games are finished."""
    games = [
        GameScoreEntryDTO(
            game_id="01",
            home_team_id=1, home_team_name="H1", home_team_tri="H1",
            away_team_id=2, away_team_name="A1", away_team_tri="A1",
            status=GameStatus.FINAL,
        ),
        GameScoreEntryDTO(
            game_id="02",
            home_team_id=3, home_team_name="H2", home_team_tri="H2",
            away_team_id=4, away_team_name="A2", away_team_tri="A2",
            status=GameStatus.FINAL,
        ),
    ]
    sb = ScoreboardDTO(date_str="2026-10-24", games=games)
    assert calculate_scoreboard_ttl(sb) == 43200


def test_calculate_scoreboard_ttl_all_scheduled():
    """Verify TTL is 900 seconds (15m) when all games are upcoming."""
    games = [
        GameScoreEntryDTO(
            game_id="01",
            home_team_id=1, home_team_name="H1", home_team_tri="H1",
            away_team_id=2, away_team_name="A1", away_team_tri="A1",
            status=GameStatus.SCHEDULED,
        ),
        GameScoreEntryDTO(
            game_id="02",
            home_team_id=3, home_team_name="H2", home_team_tri="H2",
            away_team_id=4, away_team_name="A2", away_team_tri="A2",
            status=GameStatus.SCHEDULED,
        ),
    ]
    sb = ScoreboardDTO(date_str="2026-10-24", games=games)
    assert calculate_scoreboard_ttl(sb) == 900


def test_calculate_scoreboard_ttl_empty_games():
    """Verify default 900 seconds for day without games."""
    sb = ScoreboardDTO(date_str="2026-10-24", games=[])
    assert calculate_scoreboard_ttl(sb) == 900


@pytest.mark.asyncio
async def test_cache_service_scoreboard_ttl_lifecycle():
    """Verify CacheService preserves scoreboard DTO with adaptive TTL."""
    cache = CacheService()
    games = [
        GameScoreEntryDTO(
            game_id="01",
            home_team_id=1, home_team_name="H1", home_team_tri="H1",
            away_team_id=2, away_team_name="A1", away_team_tri="A1",
            status=GameStatus.LIVE,
        )
    ]
    sb = ScoreboardDTO(date_str="2026-10-24", games=games)
    key = "stats:scoreboard:2026-10-24"
    ttl = calculate_scoreboard_ttl(sb)
    assert ttl == 45

    await cache.set(key, sb, ttl=ttl)
    retrieved = await cache.get(key)
    assert retrieved is not None
    assert retrieved.date_str == "2026-10-24"
    assert len(retrieved.games) == 1
    assert retrieved.games[0].status == GameStatus.LIVE
