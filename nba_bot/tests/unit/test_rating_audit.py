"""Verification and audit unit tests for NBA player rating model and submetrics calculations."""
import pytest
from bot.services.percentile_rating_service import PercentileRatingService


def test_audit_submetrics_values_and_sanity():
    """Verify submetric calculations, scale alignment, and overall rating on canonical legends."""
    percentile_service = PercentileRatingService()

    # 1. Michael Jordan 1995-96 (G)
    rating_mj = percentile_service.calculate_player_rating(player_id=893, season="1995-96")
    assert rating_mj.metrics.scoring >= 98, f"Jordan SCO failed: {rating_mj.metrics.scoring}"
    assert rating_mj.metrics.impact >= 97, f"Jordan IMP failed: {rating_mj.metrics.impact}"
    assert rating_mj.overall >= 98, f"Jordan OVR failed: {rating_mj.overall}"

    # 2. Stephen Curry 2015-16 (G)
    rating_sc = percentile_service.calculate_player_rating(player_id=201939, season="2015-16")
    assert rating_sc.metrics.scoring >= 98, f"Curry SCO failed: {rating_sc.metrics.scoring}"
    assert rating_sc.metrics.impact >= 97, f"Curry IMP failed: {rating_sc.metrics.impact}"
    assert rating_sc.overall >= 97, f"Curry OVR failed: {rating_sc.overall}"

    # 3. Shaquille O'Neal 1999-00 (C)
    rating_shaq = percentile_service.calculate_player_rating(player_id=406, season="1999-00")
    assert rating_shaq.metrics.scoring >= 98, f"Shaq SCO failed: {rating_shaq.metrics.scoring}"
    assert rating_shaq.metrics.rebounding >= 98, f"Shaq REB failed: {rating_shaq.metrics.rebounding}"
    assert rating_shaq.metrics.impact >= 97, f"Shaq IMP failed: {rating_shaq.metrics.impact}"
    assert rating_shaq.overall >= 98, f"Shaq OVR failed: {rating_shaq.overall}"

    # 4. Larry Bird 1985-86 (F)
    rating_bird = percentile_service.calculate_player_rating(player_id=1449, season="1985-86")
    assert rating_bird.metrics.scoring >= 97, f"Bird SCO failed: {rating_bird.metrics.scoring}"
    assert rating_bird.metrics.playmaking >= 95, f"Bird PLM failed: {rating_bird.metrics.playmaking}"
    assert rating_bird.metrics.rebounding >= 97, f"Bird REB failed: {rating_bird.metrics.rebounding}"
    assert rating_bird.metrics.impact >= 97, f"Bird IMP failed: {rating_bird.metrics.impact}"
    assert rating_bird.overall >= 97, f"Bird OVR failed: {rating_bird.overall}"


@pytest.mark.asyncio
async def test_audit_submetrics_async_compatibility():
    """Verify async compatibility when calling calculate_player_rating with await."""
    percentile_service = PercentileRatingService()
    rating = await percentile_service.calculate_player_rating(player_id=893, season="1995-96")
    assert rating.overall >= 98
    assert rating.metrics.scoring >= 98
    assert rating.metrics.impact >= 97
