"""Unit tests for Playoff Bracket Round Filtering Fix and Informational Empty States."""
import pytest

from bot.analytics.rules.playoffs_history import (
    CURATED_PLAYOFFS_SERIES,
    build_playoffs_summary,
)
from bot.presentation.grid_formatter import format_playoffs_summary_view
from bot.schemas.archive import PlayoffsSeriesEntryDTO, SeasonPlayoffsSummaryDTO


def test_bracket_round1_filtering_curated_season():
    """Verify round1 filter outputs only 1st round series and strictly excludes Finals."""
    summary = build_playoffs_summary("2017-18", "Golden State Warriors", "Cleveland Cavaliers", "4-0")
    view = format_playoffs_summary_view(summary, round_filter="round1")

    assert "Первый раунд" in view
    assert "Первый раунд" in view and "Восточная конференция" in view
    # Finals series must NOT be displayed in table
    assert "Finals" not in view
    assert "ECF" not in view
    assert "WCF" not in view


def test_bracket_semis_filtering_curated_season():
    """Verify semis filter outputs only conference semifinals."""
    summary = build_playoffs_summary("1995-96", "Chicago Bulls", "Seattle SuperSonics", "4-2")
    view = format_playoffs_summary_view(summary, round_filter="semis")

    assert "Полуфиналы конференций" in view
    assert "Полуфиналы" in view and "Восточная конференция" in view
    assert "Finals" not in view
    assert "E-R1" not in view
    assert "ECF" not in view


def test_bracket_conf_finals_filtering_curated_season():
    """Verify conf_finals filter outputs only ECF and WCF series."""
    summary = build_playoffs_summary("1997-98", "Chicago Bulls", "Utah Jazz", "4-2")
    view = format_playoffs_summary_view(summary, round_filter="conf_finals")

    assert "Финалы конференций" in view
    assert "Финалы конференций" in view
    assert "Восточная конференция" in view
    assert "Западная конференция" in view
    assert "Finals" not in view


def test_bracket_finals_filtering():
    """Verify finals filter outputs only the NBA Finals series."""
    summary = build_playoffs_summary("2015-16", "Cleveland Cavaliers", "Golden State Warriors", "4-3")
    view = format_playoffs_summary_view(summary, round_filter="finals")

    assert "Финал NBA" in view
    assert "Финал NBA" in view
    assert "ECF" not in view
    assert "WCF" not in view
    assert "E-Sem" not in view
    assert "E-R1" not in view


def test_bracket_filtering_empty_round_displays_notice_and_no_finals():
    """Verify that when early rounds are not available in a summary, notice is shown and Finals is NOT displayed."""
    summary = SeasonPlayoffsSummaryDTO(
        season="1974-75",
        champion="Golden State Warriors",
        finals_score="4-0",
        series=[
            PlayoffsSeriesEntryDTO(
                round_name="Finals",
                team_1="GSW",
                team_2="WAS",
                score="4-0",
                winner="GSW",
            )
        ],
    )
    r1_view = format_playoffs_summary_view(summary, round_filter="round1")

    assert "Первый раунд" in r1_view
    assert "Нет данных для раунда" in r1_view
    # Finals series must NOT appear in 1st round view
    assert "Finals" not in r1_view

    semis_view = format_playoffs_summary_view(summary, round_filter="semis")
    assert "Нет данных для раунда" in semis_view
    assert "Finals" not in semis_view


def test_bracket_all_lines_strictly_under_30_chars():
    """Verify all table rows in format_playoffs_summary_view satisfy <= 30 chars constraint."""
    summary = build_playoffs_summary("2023-24", "Boston Celtics", "Dallas Mavericks", "4-1")

    for rf in ("round1", "semis", "conf_finals", "finals", "all"):
        rendered = format_playoffs_summary_view(summary, round_filter=rf)
        assert "<pre>" in rendered and "</pre>" in rendered
        pre_content = rendered.split("<pre>")[1].split("</pre>")[0].strip()
        for line in pre_content.splitlines():
            assert len(line) <= 30, f"Round {rf}: Line '{line}' has len {len(line)} > 30"

    # Also check empty round
    empty_summary = SeasonPlayoffsSummaryDTO(
        season="1950-51",
        champion="Rochester Royals",
        finals_score="4-3",
        series=[],
    )
    rendered_empty = format_playoffs_summary_view(empty_summary, round_filter="round1")
    pre_empty = rendered_empty.split("<pre>")[1].split("</pre>")[0].strip()
    for line in pre_empty.splitlines():
        assert len(line) <= 30, f"Empty view: Line '{line}' has len {len(line)} > 30"


def test_all_rounds_are_grouped_once_and_historical_divisions_stay_divisions():
    modern = build_playoffs_summary("2017-18", "Golden State Warriors", "Cleveland Cavaliers", "4-0")
    rendered = format_playoffs_summary_view(modern, round_filter="all")
    assert rendered.count("<b>Первый раунд</b>") == 1
    assert rendered.count("<b>Полуфиналы конференций</b>") == 1
    assert rendered.count("<b>Финалы конференций</b>") == 1
    assert rendered.count("<b>Финал NBA</b>") == 1
    displayed_series = sum(
        1 for line in rendered.splitlines()
        if line.startswith("│") and not set(line.strip("│ ")) <= {"─", "┌", "┐", "└", "┘"}
    )
    assert displayed_series == len(modern.series)
    assert rendered.index("<b>Первый раунд</b>") < rendered.index("<b>Полуфиналы конференций</b>")
    assert rendered.index("<b>Полуфиналы конференций</b>") < rendered.index("<b>Финалы конференций</b>")
    assert rendered.index("<b>Финалы конференций</b>") < rendered.index("<b>Финал NBA</b>")

    historic = build_playoffs_summary("1960-61", "Boston Celtics", "St. Louis Hawks", "4-1")
    historic_view = format_playoffs_summary_view(historic, round_filter="all")
    assert "Восточный дивизион" in historic_view
    assert "Западный дивизион" in historic_view
    assert "Восточная конференция" not in historic_view
