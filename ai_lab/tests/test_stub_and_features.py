"""Unit tests for ai_lab stub service, feature extractor, formatting and dataset adapter."""
import json
import pytest
from nba_model_lab.contracts import (
    AIAnalyticsPayloadDTO,
    OfficialMetricsDTO,
    PlayerFeatureVectorDTO,
)
from nba_model_lab.features import ModelFeatureExtractor
from nba_model_lab.services.stub import StubAIAnalyticsService
from nba_model_lab.presentation.formatting import format_ai_analytics_screen
from nba_model_lab.adapters.dataset_adapter import DatasetAdapter


def test_model_feature_extractor_assemble_vector():
    metrics = OfficialMetricsDTO(
        game_score=20.5,
        true_shooting_pct=0.62,
        effective_fg_pct=0.55,
        ast_to_tov_ratio=2.5,
        three_point_attempt_rate=0.45,
        free_throw_attempt_rate=0.30,
        stocks_per_game=1.8,
    )
    raw = {"PTS": 25.0, "REB": 5.0, "AST": 7.0}
    vector = ModelFeatureExtractor.assemble_vector(
        player_id=2544,
        player_name="LeBron James",
        season="2012-13",
        position="F",
        metrics=metrics,
        raw_box_score=raw,
        team_pace=96.5,
        team_win_pct=0.805,
    )
    assert vector.player_id == 2544
    assert vector.player_name == "LeBron James"
    assert vector.season == "2012-13"
    assert vector.metrics.game_score == 20.5
    assert vector.team_context["Pace"] == 96.5


@pytest.mark.asyncio
async def test_stub_ai_analytics_service_contract():
    service = StubAIAnalyticsService()
    payload = await service.get_ai_insight(player_id=2544, season="2024-25")
    assert isinstance(payload, AIAnalyticsPayloadDTO)
    assert payload.player_id == 2544
    assert payload.season == "2024-25"
    assert payload.is_ai_available is False
    assert "обучения" in payload.ai_tactical_summary

    screen = format_ai_analytics_screen(payload, player_name="LeBron James")
    assert "AI LAB" in screen
    assert "LeBron James" in screen


def test_dataset_adapter_read_and_export(tmp_path):
    adapter = DatasetAdapter(data_dir=tmp_path)
    filename = "export.json"

    metrics = OfficialMetricsDTO(
        game_score=20.5,
        true_shooting_pct=0.62,
        effective_fg_pct=0.55,
        ast_to_tov_ratio=2.5,
        three_point_attempt_rate=0.45,
        free_throw_attempt_rate=0.30,
        stocks_per_game=1.8,
    )
    vector = ModelFeatureExtractor.assemble_vector(
        player_id=2544,
        player_name="LeBron James",
        season="2012-13",
        position="F",
        metrics=metrics,
        raw_box_score={"PTS": 25.0},
    )

    written = adapter.save_feature_vectors([vector], filename)
    assert written.exists()
    loaded = adapter.load_feature_vectors(filename)
    assert len(loaded) == 1
    assert loaded[0].player_id == 2544
    assert loaded[0].player_name == "LeBron James"
