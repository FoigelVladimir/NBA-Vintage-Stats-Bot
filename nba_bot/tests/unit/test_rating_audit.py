"""Verification and audit unit tests for NBA player rating model and submetrics calculations."""
import pytest
from bot.services.percentile_rating_service import PercentileRatingService


def test_rating_without_population_benchmarks_stays_unknown():
    """A famous name does not substitute for the population needed to compute percentiles."""
    service = PercentileRatingService()
    for player, season in ((893,'1995-96'),(201939,'2015-16'),(406,'1999-00'),(1449,'1985-86')):
        assert service.calculate_player_rating(player_id=player, season=season) is None


@pytest.mark.asyncio
async def test_audit_submetrics_async_compatibility():
    service = PercentileRatingService()
    assert await service.calculate_player_rating(player_id=893, season='1995-96') is None
