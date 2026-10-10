"""Unit tests for deterministic percentile rating model and visual card presentation."""
import pytest

from nba_model_lab.contracts import PlayerRatingDTO, SubMetricsDTO
from nba_model_lab.ratings import PercentileRatingService
from nba_model_lab.presentation.formatting import format_player_rating_card


def test_submetric_score_monotonic_cdf_and_zero_variance():
    """Verify mathematical accuracy of monotonic normal CDF projection into 40–99 scale."""
    # Z = -10.0 -> 40
    assert PercentileRatingService.calculate_submetric_score(-10.0) == 40
    # Z = +10.0 -> 99
    assert PercentileRatingService.calculate_submetric_score(10.0) == 99
    # Z = 0.0 -> 75
    assert PercentileRatingService.calculate_submetric_score(0.0) == 75
    assert PercentileRatingService.calculate_sigmoid_score(0.0) == 75
    # Z = +1.0 -> 93
    assert PercentileRatingService.calculate_submetric_score(1.0) == 93
    # Z = +2.0 -> 98
    assert PercentileRatingService.calculate_submetric_score(2.0) == 98
    # Z = +2.6 -> 99
    assert PercentileRatingService.calculate_submetric_score(2.6) == 99
    # Z = -1.0 -> 50
    assert PercentileRatingService.calculate_submetric_score(-1.0) == 50
    # Z <= -2.5 -> 40
    assert PercentileRatingService.calculate_submetric_score(-2.5) == 40

    # std == 0 protection
    z_zero = PercentileRatingService.calculate_z(25.0, mean=20.0, std=0.0)
    assert z_zero == 0.0
    assert PercentileRatingService.calculate_submetric_score(z_zero) == 75

    inv_z_zero = PercentileRatingService.calculate_inv_z(2.0, mean=2.0, std=0.0)
    assert inv_z_zero == 0.0
    assert PercentileRatingService.calculate_submetric_score(inv_z_zero) == 75


def test_player_rating_card_formatting():
    """Verify monospace layout of player rating card."""
    dto = PlayerRatingDTO(
        player_id=2544,
        player_name="LeBron James",
        season="2012-13",
        position="F",
        era_badge="🏀 СОВРЕМ.",
        tier_label="СУПЕРЗВЕЗДА",
        overall=99,
        metrics=SubMetricsDTO(
            scoring=98,
            playmaking=95,
            defense=94,
            rebounding=90,
            impact=99,
        ),
        games_played=76,
        qualification_met=True,
    )
    card = format_player_rating_card(dto)
    assert "⭐ OVR: 99 [СУПЕРЗВЕЗДА]" in card
    assert "SCO 98" in card
    assert "IMP 99" in card
    assert "<pre>" in card
