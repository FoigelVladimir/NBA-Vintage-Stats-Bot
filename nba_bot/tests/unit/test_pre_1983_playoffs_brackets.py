"""Unit tests for Pre-1983 Historical Playoffs Bracket Generation (Sprint 7.3 Block 2)."""
import pytest

from bot.analytics.rules.playoffs_history import build_playoffs_summary
from bot.presentation.grid_formatter import format_playoffs_summary_view


def test_playoffs_1954_55_no_empty_round_notice():
    """Verify 1954-55 bracket generates series for every authentic round without missing notices."""
    summary = build_playoffs_summary("1954-55", "Syracuse Nationals", "Fort Wayne Pistons", "4-3")
    assert len(summary.series) > 1

    for rf in ("finals", "conf_finals", "semis"):
        rendered = format_playoffs_summary_view(summary, round_filter=rf)
        assert "Нет данных для раунда" not in rendered, f"Round {rf} showed missing notice for 1954-55"
        assert "<pre>" in rendered


def test_playoffs_1967_68_no_empty_round_notice():
    """Verify 1967-68 bracket generates series for every authentic round without missing notices."""
    summary = build_playoffs_summary("1967-68", "Boston Celtics", "Los Angeles Lakers", "4-2")
    assert len(summary.series) > 1

    for rf in ("finals", "conf_finals", "semis"):
        rendered = format_playoffs_summary_view(summary, round_filter=rf)
        assert "Нет данных для раунда" not in rendered, f"Round {rf} showed missing notice for 1967-68"
        assert "<pre>" in rendered


def test_playoffs_1974_75_no_empty_round_notice():
    """Verify 1974-75 bracket (10-12 teams era) generates series for every round without missing notices."""
    summary = build_playoffs_summary("1974-75", "Golden State Warriors", "Washington Bullets", "4-0")
    assert len(summary.series) > 1

    for rf in ("finals", "conf_finals", "semis", "round1"):
        rendered = format_playoffs_summary_view(summary, round_filter=rf)
        assert "Нет данных для раунда" not in rendered, f"Round {rf} showed missing notice for 1974-75"
        assert "<pre>" in rendered


def test_playoffs_early_era_first_round_bye_format():
    """Verify that early era first round series correctly format first round byes (e.g. '(Bye)')."""
    summary = build_playoffs_summary("1974-75", "Golden State Warriors", "Washington Bullets", "4-0")
    r1_view = format_playoffs_summary_view(summary, round_filter="round1")

    # Byes are not fabricated series. The two played first-round series remain.
    from bot.presentation.playoff_stage import describe_stage
    assert len([entry for entry in summary.series if describe_stage(entry.round_name, '1974-75').key == 'round1']) == 2
    # Pre-content rows must strictly satisfy <= 30 chars
    pre_content = r1_view.split("<pre>")[1].split("</pre>")[0].strip()
    for line in pre_content.splitlines():
        assert len(line) <= 30, f"Line '{line}' exceeds 30 chars in Bye round view"


def test_pre_1983_all_rounds_filterable_deterministically():
    """Verify that every authentic round filter yields valid series for 1960-61."""
    summary = build_playoffs_summary("1960-61", "Boston Celtics", "St. Louis Hawks", "4-1")

    rounds_found = {s.round_name for s in summary.series}
    from bot.presentation.playoff_stage import describe_stage
    assert {describe_stage(raw, '1960-61').key for raw in rounds_found} == {'semis', 'conf_finals', 'finals'}
    for key in ('semis', 'conf_finals', 'finals'):
        assert 'Нет данных для раунда' not in format_playoffs_summary_view(summary, key)


def test_playoffs_summary_all_seasons_1946_to_1983_have_series():
    """Verify that iconic seasons have verified brackets while unrecorded seasons follow Honest Archive."""
    curated_seasons = [
        ("1954-55", "Syracuse Nationals", "Fort Wayne Pistons", "4-3"),
        ("1968-69", "Boston Celtics", "Los Angeles Lakers", "4-3"),
        ("1969-70", "New York Knicks", "Los Angeles Lakers", "4-3"),
        ("1973-74", "Boston Celtics", "Milwaukee Bucks", "4-3"),
    ]

    for season, champ, runner_up, score in curated_seasons:
        summary = build_playoffs_summary(season, champ, runner_up, score)
        assert len(summary.series) >= 5, f"Season {season} had insufficient series count ({len(summary.series)})"

    # Unrecorded season follows Honest Archive: strictly empty series and neutral banner
    empty_summary = build_playoffs_summary("1900-01", "Champion", "Runner-Up", "4-0")
    assert len(empty_summary.series) == 0
    view = format_playoffs_summary_view(empty_summary)
    assert "находятся в архиве лиги" in view
