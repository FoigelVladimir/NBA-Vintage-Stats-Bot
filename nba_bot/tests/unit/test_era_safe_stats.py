"""Unit tests for Era-Safe Nullable DTOs and Statistical Extraction."""
import pytest
from bot.analytics.feature_extractor import FeatureExtractor
from bot.schemas.ml_features import OfficialMetricsDTO
from bot.schemas.stats import PlayerAdvancedStatsDTO, PlayerSeasonStatsDTO


def test_player_season_stats_dto_early_era_none_fields():
    """Verify that PlayerSeasonStatsDTO supports None for missing historical statistics without falling back to 0.0."""
    dto = PlayerSeasonStatsDTO(
        season="1961-62",
        team_abbreviation="PHW",
        gp=80,
        pts_per_game=50.4,
        reb_per_game=25.7,
        ast_per_game=2.4,
        min_per_game=48.5,
        fg_pct=0.506,
        ft_pct=0.613,
        # Missing era fields must be None
        oreb_per_game=None,
        dreb_per_game=None,
        stl_per_game=None,
        blk_per_game=None,
        tov_per_game=None,
        fg3m_per_game=None,
        fg3a_per_game=None,
        fg3_pct=None,
        plus_minus_per_game=None,
    )

    assert dto.season == "1961-62"
    assert dto.pts_per_game == 50.4
    assert dto.fg3_pct is None
    assert dto.stl_per_game is None
    assert dto.blk_per_game is None
    assert dto.tov_per_game is None
    assert dto.oreb_per_game is None
    assert dto.plus_minus_per_game is None
    assert dto.stl is None
    assert dto.blk is None


def test_official_metrics_dto_early_era_none_metrics():
    """Verify that OfficialMetricsDTO supports None across metrics absent in early eras."""
    metrics = OfficialMetricsDTO(
        true_shooting_pct=0.536,
        free_throw_attempt_rate=0.435,
        # Absent metrics
        game_score=None,
        effective_fg_pct=None,
        ast_to_tov_ratio=None,
        three_point_attempt_rate=None,
        stocks_per_game=None,
        plus_minus_per_game=None,
        on_court_net_rating=None,
        off_court_net_rating=None,
        on_off_differential=None,
    )

    assert metrics.true_shooting_pct == 0.536
    assert metrics.game_score is None
    assert metrics.effective_fg_pct is None
    assert metrics.three_point_attempt_rate is None
    assert metrics.ast_to_tov_ratio is None
    assert metrics.stocks_per_game is None
    assert metrics.plus_minus_per_game is None
    assert metrics.on_off_differential is None


def test_extract_official_metrics_era_restrictions_1961_season():
    """Verify that feature extractor does not fabricate 0.0 values for 1961-62 historical season."""
    season = PlayerSeasonStatsDTO(
        season="1961-62",
        gp=80,
        pts_per_game=50.4,
        reb_per_game=25.7,
        ast_per_game=2.4,
        fg_pct=0.506,
        ft_pct=0.613,
        stl_per_game=None,
        blk_per_game=None,
        tov_per_game=None,
        fg3_pct=None,
        plus_minus_per_game=None,
    )

    metrics = FeatureExtractor.extract_official_metrics(season)

    # Allowed in 1961: TS% and FTr
    assert metrics.true_shooting_pct is not None and metrics.true_shooting_pct > 0.50
    assert metrics.free_throw_attempt_rate is not None and metrics.free_throw_attempt_rate > 0

    # Strictly forbidden / None in 1961:
    assert metrics.effective_fg_pct is None, "eFG% requires 3PT line (introduced 1979)"
    assert metrics.three_point_attempt_rate is None, "3PAr requires 3PT line (introduced 1979)"
    assert metrics.game_score is None, "Game Score requires turnovers and split rebounds"
    assert metrics.ast_to_tov_ratio is None, "AST/TOV requires turnovers (introduced 1977)"
    assert metrics.stocks_per_game is None, "Stocks requires steals and blocks (introduced 1973)"
    assert metrics.plus_minus_per_game is None, "+/- requires play-by-play (introduced 1996)"
    assert metrics.on_off_differential is None, "On/Off requires play-by-play (introduced 1996)"


def test_extract_official_metrics_modern_season_fully_populated():
    """Verify that feature extractor computes all modern metrics for 2024-25 season."""
    season = PlayerSeasonStatsDTO(
        season="2024-25",
        gp=50,
        pts_per_game=28.5,
        reb_per_game=6.5,
        ast_per_game=8.2,
        stl_per_game=1.4,
        blk_per_game=0.5,
        tov_per_game=2.8,
        fg_pct=0.485,
        fg3_pct=0.395,
        ft_pct=0.885,
        plus_minus_per_game=5.2,
    )
    adv = PlayerAdvancedStatsDTO(
        on_court_net_rating=115.4,
        off_court_net_rating=106.2,
        on_off_differential=9.2,
        plus_minus_per_game=5.2,
    )

    metrics = FeatureExtractor.extract_official_metrics(season, adv)

    assert metrics.true_shooting_pct is not None and metrics.true_shooting_pct > 0.55
    assert metrics.effective_fg_pct is not None and metrics.effective_fg_pct > 0.50
    assert metrics.three_point_attempt_rate is not None and metrics.three_point_attempt_rate > 0.30
    assert metrics.game_score is not None and metrics.game_score > 15.0
    assert metrics.ast_to_tov_ratio is not None and metrics.ast_to_tov_ratio > 2.0
    assert metrics.stocks_per_game is not None and metrics.stocks_per_game == 1.9
    assert metrics.plus_minus_per_game == 5.2
    assert metrics.on_court_net_rating == 115.4
    assert metrics.off_court_net_rating == 106.2
    assert metrics.on_off_differential == 9.2
