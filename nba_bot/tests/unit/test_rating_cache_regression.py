"""Public rating facade must leave a readable, expiring cache entry."""
import pytest
from bot.services.percentile_rating_service import PercentileRatingService


@pytest.mark.xfail(strict=True, raises=AttributeError, reason="baseline writes DTO instead of CacheEntry")
async def test_canonical_rating_can_be_read_twice():
    service = PercentileRatingService()
    first = await service.calculate_player_rating(893, "1995-96")
    cached = await service.cache.get("stats:player:893:rating:1995-96")
    assert cached.model_dump() == first.model_dump()
    second = await service.calculate_player_rating(893, "1995-96")
    assert second.model_dump() == first.model_dump()
