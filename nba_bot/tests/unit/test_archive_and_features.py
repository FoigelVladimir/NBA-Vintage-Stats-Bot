"""Unit tests for Archive DTOs, Feature Extractor, and Baseline ML Power Service."""
import pytest
from pydantic import ValidationError

from bot.analytics.feature_extractor import FeatureExtractor
from bot.database.seed_archive_data import HISTORICAL_SEASONS
from bot.schemas.archive import (
    AllNBAPlayerDTO,
    AllNBATeamDTO,
    AllStarGameSummaryDTO,
    AllStarPlayerDTO,
    SeasonArchiveDTO,
)
from bot.schemas.ml_features import (
    DefensiveFeaturesDTO,
    MLInferenceResultDTO,
    OffensiveFeaturesDTO,
    PlayerFeatureVectorDTO,
)
from bot.services.baseline_power_service import BaselinePowerService
from tests.conftest import MockStatsProvider


def test_archive_and_ml_dtos_immutability():
    """Verify that all Sprint 4 Pydantic DTOs are strictly frozen and immutable."""
    offense = OffensiveFeaturesDTO(
        scoring_volume=25.0,
        true_shooting_pct=0.60,
        usage_rate=28.5,
        playmaking_factor=2.5,
        scoring_efficiency_score=85.0,
    )
    with pytest.raises(ValidationError):
        offense.scoring_volume = 30.0

    defense = DefensiveFeaturesDTO(
        stocks_per_game=2.5,
        defensive_rebound_share=6.0,
        defensive_impact_score=78.0,
    )
    with pytest.raises(ValidationError):
        defense.stocks_per_game = 3.0

    vector = PlayerFeatureVectorDTO(
        player_id=893,
        player_name="Michael Jordan",
        season="1995-96",
        position="G",
        offense=offense,
        defense=defense,
        team_pace=95.0,
        team_win_pct=0.878,
    )
    with pytest.raises(ValidationError):
        vector.player_name = "Kobe Bryant"

    inference = MLInferenceResultDTO(
        overall_power_rating=96.5,
        offense_rating=98.0,
        defense_rating=94.0,
        archetype="Elite Two-Way Guard",
        analytical_conclusion="Legendary impact",
    )
    with pytest.raises(ValidationError):
        inference.overall_power_rating = 99.0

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
        season_dto.champion_name = "Jazz"

    all_nba_dto = AllNBATeamDTO(
        season="1995-96",
        team_number=1,
        players=[AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI")],
    )
    with pytest.raises(ValidationError):
        all_nba_dto.team_number = 2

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
        all_star_dto.team_1_score = 130


def test_ts_percentage_calculation():
    """Verify True Shooting Percentage (TS%) formula: PTS / (2 * (FGA + 0.44 * FTA))."""
    # 30 pts, 20 FGA, 5 FTA -> 30 / (2 * (20 + 2.2)) = 30 / 44.4 = 0.6756...
    ts = FeatureExtractor.calculate_ts_pct(pts=30.0, fga=20.0, fta=5.0)
    assert pytest.approx(ts, 0.001) == 0.676

    # Zero denominator edge case guardrail
    ts_zero = FeatureExtractor.calculate_ts_pct(pts=0.0, fga=0.0, fta=0.0)
    assert ts_zero == 0.0


def test_playmaking_factor_calculation():
    """Verify playmaking factor: AST / (TOV + 0.1) with division-by-zero protection."""
    # 8 AST, 2 TOV -> 8 / 2.1 = 3.81
    pm = FeatureExtractor.calculate_playmaking_factor(ast=8.0, tov=2.0)
    assert pytest.approx(pm, 0.01) == 3.81

    # 10 AST, 0 TOV -> 10 / 0.1 = 100.0
    pm_clean = FeatureExtractor.calculate_playmaking_factor(ast=10.0, tov=0.0)
    assert pytest.approx(pm_clean, 0.1) == 100.0


def test_baseline_power_formulas():
    """Verify exact formula calculations for Offense, Defense, and Overall Power Rating."""
    # Offense Score = min(100.0, (PTS * 1.8) + (TS_PCT * 40.0) + (AST * 2.2) - (TOV * 2.0))
    pts = 25.0
    ts = 0.60
    ast = 8.0
    tov = 3.0
    expected_offense = min(100.0, (25.0 * 1.8) + (0.60 * 40.0) + (8.0 * 2.2) - (3.0 * 2.0))
    # (45.0) + (24.0) + (17.6) - (6.0) = 80.6
    assert pytest.approx(expected_offense, 0.01) == 80.6
    calculated_offense = BaselinePowerService.calculate_offense_score(pts, ts, ast, tov)
    assert pytest.approx(calculated_offense, 0.01) == 80.6

    # Defense Score = min(100.0, (DREB * 2.5) + (BLK * 8.0) + (STL * 9.0) + (Team_Win_PCT * 20.0))
    dreb = 6.0
    blk = 1.0
    stl = 1.5
    win_pct = 0.75
    expected_defense = min(100.0, (6.0 * 2.5) + (1.0 * 8.0) + (1.5 * 9.0) + (0.75 * 20.0))
    # 15.0 + 8.0 + 13.5 + 15.0 = 51.5
    assert pytest.approx(expected_defense, 0.01) == 51.5
    calculated_defense = BaselinePowerService.calculate_defense_score(dreb, blk, stl, win_pct)
    assert pytest.approx(calculated_defense, 0.01) == 51.5

    # Overall Power = 0.6 * Offense + 0.4 * Defense
    expected_power = (0.6 * 80.6) + (0.4 * 51.5)
    # 48.36 + 20.6 = 68.96 -> round 1 decimal -> 69.0
    calculated_power = BaselinePowerService.calculate_overall_power(calculated_offense, calculated_defense)
    assert pytest.approx(calculated_power, 0.1) == round(expected_power, 1)


def test_archetype_classification():
    """Verify tactical archetype classification logic based on position and ratings."""
    # Guard with high offense and high defense
    arch1 = BaselinePowerService.classify_archetype(offense=82.0, defense=75.0, position="G")
    assert arch1 == "Elite Two-Way Guard"

    # Forward with high offense
    arch2 = BaselinePowerService.classify_archetype(offense=85.0, defense=50.0, position="F")
    assert arch2 == "Offensive Engine"

    # Center with high defense
    arch3 = BaselinePowerService.classify_archetype(offense=60.0, defense=75.0, position="C")
    assert arch3 == "Rim Protecting Big"

    # Balanced all-around player
    arch4 = BaselinePowerService.classify_archetype(offense=72.0, defense=72.0, position="F")
    assert arch4 == "All-Around Impact Player"

    # Role player / contributor
    arch5 = BaselinePowerService.classify_archetype(offense=55.0, defense=50.0, position="G")
    assert arch5 == "Solid Contributor"


def test_analytical_conclusion_generation():
    """Verify structured analytical conclusion format ready for LLM substitution in Sprint 6."""
    inference = BaselinePowerService.generate_conclusion(
        player_name="Michael Jordan",
        season="1995-96",
        position="G",
        overall_power=96.4,
        offense_score=98.0,
        defense_score=94.0,
        archetype="Elite Two-Way Guard",
    )
    assert isinstance(inference, MLInferenceResultDTO)
    assert inference.overall_power_rating == 96.4
    assert inference.offense_rating == 98.0
    assert inference.defense_rating == 94.0
    assert inference.archetype == "Elite Two-Way Guard"
    assert "Michael Jordan" in inference.analytical_conclusion
    assert "1995-96" in inference.analytical_conclusion
    assert "96.4/100" in inference.analytical_conclusion
    assert "Elite Two-Way Guard" in inference.analytical_conclusion


def test_historical_seasons_decade_integrity():
    """Verify that all 78 historical seasons are properly categorized across decades."""
    assert len(HISTORICAL_SEASONS) >= 78

    decades = {s["decade"] for s in HISTORICAL_SEASONS}
    expected_decades = {
        "2020s", "2010s", "2000s", "1990s", "1980s", "1970s", "1960s", "1950s & 40s"
    }
    assert expected_decades.issubset(decades)

    # Every season must have valid mandatory fields
    for s in HISTORICAL_SEASONS:
        assert s["season_id"] is not None
        assert s["decade"] in expected_decades
        assert s["champion_name"] is not None
        assert s["runner_up_name"] is not None
        assert s["finals_score"] is not None
