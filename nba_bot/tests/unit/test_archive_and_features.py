"""Unit tests for Archive DTOs, Official NBA Metrics, and Hollinger Game Score Benchmarks."""
import pytest
from pydantic import ValidationError

from bot.analytics.feature_extractor import FeatureExtractor
from tests.fixtures.seed_archive_data import HISTORICAL_SEASONS
from bot.schemas.archive import (
    AllNBAPlayerDTO,
    AllNBATeamDTO,
    AllStarGameSummaryDTO,
    AllStarPlayerDTO,
    SeasonArchiveDTO,
)
from bot.schemas.ml_features import (
    AIAnalyticsPayloadDTO,
    OfficialMetricsDTO,
    PlayerFeatureVectorDTO,
)
from bot.schemas.stats import PlayerAdvancedStatsDTO, PlayerSeasonStatsDTO


def test_archive_and_ml_dtos_immutability():
    """Verify that all Sprint 5.1 official Pydantic DTOs are strictly frozen and immutable."""
    metrics = OfficialMetricsDTO(
        game_score=21.4,
        true_shooting_pct=0.642,
        effective_fg_pct=0.587,
        ast_to_tov_ratio=2.85,
        three_point_attempt_rate=0.580,
        free_throw_attempt_rate=0.240,
        stocks_per_game=1.4,
    )
    with pytest.raises(ValidationError):
        metrics.game_score = 25.0  # type: ignore[misc]

    vector = PlayerFeatureVectorDTO(
        player_id=893,
        player_name="Michael Jordan",
        season="1995-96",
        position="G",
        metrics=metrics,
        raw_box_score={"PTS": 30.4, "REB": 6.6, "AST": 4.3, "STL": 2.2, "BLK": 0.5, "FG_PCT": 0.495, "FT_PCT": 0.834},
        team_context={"Pace": 95.0, "Win_PCT": 0.878},
    )
    with pytest.raises(ValidationError):
        vector.player_name = "Kobe Bryant"  # type: ignore[misc]

    ai_payload = AIAnalyticsPayloadDTO(
        player_id=893,
        season="1995-96",
        is_ai_available=False,
    )
    with pytest.raises(ValidationError):
        ai_payload.is_ai_available = True  # type: ignore[misc]

    season_dto = SeasonArchiveDTO(
        season_id="1995-96",
        decade="1990s",
        champion_name="Chicago Bulls",
        champion_team_id=1610612741,
        runner_up_name="Seattle SuperSonics",
        finals_score="4-2",
        finals_mvp="Michael Jordan",
        season_mvp="Michael Jordan",
        scoring_leader="Michael Jordan (30.4)",
    )
    with pytest.raises(ValidationError):
        season_dto.champion_name = "Jazz"  # type: ignore[misc]

    all_nba_dto = AllNBATeamDTO(
        season="1995-96",
        team_number=1,
        players=[AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI")],
    )
    with pytest.raises(ValidationError):
        all_nba_dto.team_number = 2  # type: ignore[misc]

    all_star_dto = AllStarGameSummaryDTO(
        season="1995-96",
        team_1_name="East",
        team_1_score=129,
        team_2_name="West",
        team_2_score=118,
        mvp_name="Michael Jordan",
        mvp_player_id=893,
    )
    with pytest.raises(ValidationError):
        all_star_dto.team_1_score = 130  # type: ignore[misc]


def test_ts_percentage_calculation():
    """Verify True Shooting Percentage (TS%) formula: PTS / (2 * (FGA + 0.44 * FTA))."""
    # 30 pts, 20 FGA, 5 FTA -> 30 / (2 * (20 + 2.2)) = 30 / 44.4 = 0.6756... -> 0.676
    ts = FeatureExtractor.calculate_ts_pct(pts=30.0, fga=20.0, fta=5.0)
    assert pytest.approx(ts, 0.001) == 0.676

    # Zero denominator edge case guardrail
    ts_zero = FeatureExtractor.calculate_ts_pct(pts=0.0, fga=0.0, fta=0.0)
    assert ts_zero == 0.0


def test_efg_percentage_calculation():
    """Verify Effective Field Goal Percentage (eFG%) formula: (FGM + 0.5 * FG3M) / FGA."""
    # 10 FGM, 4 FG3M, 20 FGA -> (10 + 2.0) / 20 = 12 / 20 = 0.600
    efg = FeatureExtractor.calculate_efg_pct(fgm=10.0, fg3m=4.0, fga=20.0)
    assert pytest.approx(efg, 0.001) == 0.600

    # Zero attempts guard
    assert FeatureExtractor.calculate_efg_pct(fgm=0.0, fg3m=0.0, fga=0.0) == 0.0


def test_ast_to_tov_ratio_calculation():
    """Verify official AST / TOV ratio calculation with division-by-zero protection."""
    # Standard: 8 AST, 2 TOV -> 4.0
    ratio = FeatureExtractor.calculate_ast_to_tov_ratio(ast=8.0, tov=2.0)
    assert ratio == 4.0

    # Zero turnovers: returns float(AST)
    clean_ratio = FeatureExtractor.calculate_ast_to_tov_ratio(ast=10.0, tov=0.0)
    assert clean_ratio == 10.0


def test_shot_selection_rates_3par_and_ftr():
    """Verify 3P Attempt Rate (3PAr) and FT Attempt Rate (FTr) formulas."""
    # 12 FG3A, 20 FGA -> 12 / 20 = 0.600
    assert FeatureExtractor.calculate_three_point_attempt_rate(fg3a=12.0, fga=20.0) == 0.600
    assert FeatureExtractor.calculate_three_point_attempt_rate(fg3a=0.0, fga=0.0) == 0.0

    # 6 FTA, 20 FGA -> 6 / 20 = 0.300
    assert FeatureExtractor.calculate_free_throw_attempt_rate(fta=6.0, fga=20.0) == 0.300
    assert FeatureExtractor.calculate_free_throw_attempt_rate(fta=0.0, fga=0.0) == 0.0


def test_stocks_calculation():
    """Verify Stocks (STL + BLK) defensive metric."""
    stocks = FeatureExtractor.calculate_stocks(stl=1.8, blk=0.7)
    assert stocks == 2.5


def test_hollinger_game_score_michael_jordan_benchmark():
    """Verify John Hollinger's Game Score on Michael Jordan's 69-point game (1990-03-28 vs CLE).

    Official Box Score:
        PTS=69, FGM=23, FGA=37, FTM=21, FTA=23, OREB=7, DREB=11, STL=4, AST=6, BLK=1, PF=5, TOV=2
    Official Benchmark Game Score:
        GmSc = 64.6
    """
    gmsc = FeatureExtractor.calculate_game_score(
        pts=69.0,
        fgm=23.0,
        fga=37.0,
        ftm=21.0,
        fta=23.0,
        oreb=7.0,
        dreb=11.0,
        stl=4.0,
        ast=6.0,
        blk=1.0,
        pf=5.0,
        tov=2.0,
    )
    assert gmsc == 64.6


def test_hollinger_game_score_kobe_bryant_benchmark():
    """Verify John Hollinger's Game Score on Kobe Bryant's 81-point game (2006-01-22 vs TOR).

    Official Box Score:
        PTS=81, FGM=28, FGA=46, FTM=18, FTA=20, OREB=2, DREB=4, STL=3, AST=2, BLK=1, PF=1, TOV=3
    Official Benchmark Game Score:
        GmSc = 63.5
    """
    gmsc = FeatureExtractor.calculate_game_score(
        pts=81.0,
        fgm=28.0,
        fga=46.0,
        ftm=18.0,
        fta=20.0,
        oreb=2.0,
        dreb=4.0,
        stl=3.0,
        ast=2.0,
        blk=1.0,
        pf=1.0,
        tov=3.0,
    )
    assert gmsc == 63.5


def test_extract_official_metrics_pipeline():
    """Verify FeatureExtractor.extract_official_metrics produces valid OfficialMetricsDTO."""
    season_stats = PlayerSeasonStatsDTO(
        season="2024-25",
        gp=60,
        min_per_game=35.0,
        pts_per_game=27.0,
        reb_per_game=8.0,
        ast_per_game=8.0,
        stl_per_game=1.5,
        blk_per_game=0.8,
        tov_per_game=3.0,
        fg_pct=0.51,
        fg3_pct=0.39,
        ft_pct=0.88,
    )
    adv = PlayerAdvancedStatsDTO(
        season="2024-25",
        ts_pct=0.625,
        efg_pct=0.575,
        ast_to_tov=2.67,
    )
    metrics = FeatureExtractor.extract_official_metrics(season_stats, adv)
    assert isinstance(metrics, OfficialMetricsDTO)
    assert metrics.game_score > 0.0
    assert metrics.true_shooting_pct == 0.625
    assert metrics.effective_fg_pct == 0.575
    assert metrics.ast_to_tov_ratio == 2.67
    assert metrics.three_point_attempt_rate > 0.0
    assert metrics.free_throw_attempt_rate > 0.0
    assert metrics.stocks_per_game == 2.3


def test_historical_seasons_decade_integrity():
    """Verify that all 78 historical seasons are properly categorized across decades."""
    assert len(HISTORICAL_SEASONS) >= 78

    decades = {s["decade"] for s in HISTORICAL_SEASONS}
    expected_decades = {
        "2020s", "2010s", "2000s", "1990s", "1980s", "1970s", "1960s", "1950s & 40s"
    }
    assert expected_decades.issubset(decades)

    for s in HISTORICAL_SEASONS:
        assert s["season_id"] is not None
        assert s["decade"] in expected_decades
        assert s["champion_name"] is not None
        assert s["runner_up_name"] is not None
        assert s["finals_score"] is not None
