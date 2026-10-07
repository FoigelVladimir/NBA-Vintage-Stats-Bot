"""Public rating facade must leave a readable, expiring cache entry."""
import pytest
from bot.services.percentile_rating_service import PercentileRatingService


async def test_canonical_rating_can_be_read_twice():
    service = PercentileRatingService()
    first = await service.calculate_player_rating(893, "1995-96")
    cached = await service.cache.get("stats:player:893:rating:1995-96")
    assert cached.model_dump() == first.model_dump()
    second = await service.calculate_player_rating(893, "1995-96")
    assert second.model_dump() == first.model_dump()


async def test_rating_ttl_and_explicit_async_interface(monkeypatch):
    from bot.services.percentile_rating_service import CANONICAL_BENCHMARK_PROFILES
    import bot.services.cache_service as caching
    monkeypatch.setattr("bot.services.percentile_rating_service.current_season", lambda: "1995-96")
    now = [1000.0]
    monkeypatch.setattr(caching.time, "time", lambda: now[0])
    service = PercentileRatingService()
    rating = await service.calculate_player_rating_async(893, "1995-96")
    profile = CANONICAL_BENCHMARK_PROFILES[(893, "1995-96")]
    expected = service.calculate_rating(893, profile["name"], "1995-96", profile["position"], profile["stats"])
    assert rating.model_dump() == expected.model_dump()
    now[0] += 43201
    assert await service.cache.get("stats:player:893:rating:1995-96") is None


async def test_rating_provider_fallback_preserves_real_zero(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from bot.schemas.stats import PlayerBioDTO, PlayerCareerStatsDTO
    monkeypatch.setattr("bot.services.nba_api_adapter.NBAApiAdapter._get_local_player_row", lambda _: None)
    provider = SimpleNamespace(
        get_player_bio=AsyncMock(return_value=PlayerBioDTO(player_id=999999, name="Fixture", is_active=True,
            photo_url="https://example.com/player.png")),
        get_season_detail=AsyncMock(side_effect=RuntimeError("offline")),
        get_current_season_stats=AsyncMock(side_effect=RuntimeError("offline")),
        get_career_stats=AsyncMock(return_value=PlayerCareerStatsDTO(gp_total=10, pts_per_game=0,
            reb_per_game=0, ast_per_game=0, fg_pct=0, ft_pct=None)),
    )
    service = PercentileRatingService(stats_provider=provider)
    original = service.calculate_rating
    observed = []
    def calculate(**kwargs):
        observed.append(kwargs["stats"])
        return original(**kwargs)
    monkeypatch.setattr(service, "calculate_rating", calculate)
    await service.calculate_player_rating_async(999999, "1995-96")
    assert observed[0].pts_per_game == 0
    assert observed[0].fg_pct == 0
    assert observed[0].ft_pct is None
    provider.get_current_season_stats.assert_awaited_once()
    provider.get_career_stats.assert_awaited_once()


async def test_explicit_stats_keep_priority_over_cached_canonical_profile():
    from bot.services.percentile_rating_service import CANONICAL_BENCHMARK_PROFILES
    service = PercentileRatingService()
    first = await service.calculate_player_rating_async(893, "1995-96")
    profile = CANONICAL_BENCHMARK_PROFILES[(893, "1995-96")]
    supplied = profile["stats"].model_copy(update={"pts_per_game": 0})
    second = await service.calculate_player_rating_async(893, "1995-96", stats=supplied)
    expected = service.calculate_rating(893, profile["name"], "1995-96", profile["position"], supplied)
    assert second.model_dump() == expected.model_dump()
    assert first.metrics.scoring != second.metrics.scoring
    assert (await service.cache.get("stats:player:893:rating:1995-96")).model_dump() == second.model_dump()
