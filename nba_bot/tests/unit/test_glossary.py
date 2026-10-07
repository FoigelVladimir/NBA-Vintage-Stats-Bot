from html import escape
"""Unit tests for NBA Metrics Knowledge Hub and Glossary Module."""
import pytest
from pydantic import ValidationError

from bot.analytics.glossary import (
    METRIC_GLOSSARY,
    get_all_explanations,
    get_metric_explanation,
)
from bot.handlers.glossary import format_glossary_hub, format_metric_detail
from bot.schemas.glossary import MetricExplanationDTO


def test_metric_glossary_registry_completeness():
    """Verify that all required key analytics metrics exist in the knowledge hub."""
    required_codes = {
        "TS%", "eFG%", "GmSc", "AST/TOV", "3PAr", "FTr",
        "Stocks", "+/-", "On/Off Diff", "Pace", "ORTG/DRTG"
    }
    actual_codes = set(METRIC_GLOSSARY.keys())
    assert required_codes.issubset(actual_codes), f"Missing metrics: {required_codes - actual_codes}"

    for code, dto in METRIC_GLOSSARY.items():
        assert isinstance(dto, MetricExplanationDTO)
        assert dto.code == code
        assert len(dto.title) > 0
        assert len(dto.formula) > 0
        assert len(dto.benchmark) > 0
        assert len(dto.short_desc) > 0


def test_get_metric_explanation_case_insensitivity():
    """Verify that get_metric_explanation handles exact and case-insensitive queries."""
    # Exact
    ts = get_metric_explanation("TS%")
    assert ts is not None
    assert ts.code == "TS%"

    # Case-insensitive
    efg = get_metric_explanation("efg%")
    assert efg is not None
    assert efg.code == "eFG%"

    # Plus minus
    pm = get_metric_explanation("+/-")
    assert pm is not None
    assert pm.code == "+/-"

    # Non-existent
    unknown = get_metric_explanation("UNKNOWN_METRIC_123")
    assert unknown is None


def test_get_all_explanations_returns_all_dtos():
    """Verify that get_all_explanations returns list of all registered DTOs."""
    all_metrics = get_all_explanations()
    assert len(all_metrics) == len(METRIC_GLOSSARY)
    assert all(isinstance(m, MetricExplanationDTO) for m in all_metrics)


def test_metric_explanation_dto_immutability():
    """Verify that MetricExplanationDTO is frozen and cannot be mutated."""
    dto = MetricExplanationDTO(
        code="TEST",
        title="Test Metric",
        formula="A / B",
        benchmark=">= 1.0",
        short_desc="Short description",
    )
    with pytest.raises(ValidationError):
        dto.code = "MUTATED"


def test_format_glossary_text_helpers():
    """Verify visual presentation formatters for glossary overview and metric detail."""
    hub_text = format_glossary_hub()
    assert "Справка по статам: Разбор баскетбольных терминов и метрик" in hub_text
    assert "TS%" in hub_text

    metric = get_metric_explanation("TS%")
    assert metric is not None
    detail_text = format_metric_detail(metric)
    assert escape(metric.title) in detail_text
    assert escape(metric.formula) in detail_text
    assert escape(metric.benchmark) in detail_text
    assert "Исторический контекст" in detail_text
