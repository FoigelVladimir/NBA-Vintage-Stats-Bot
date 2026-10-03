"""Unit tests for full 4-round playoffs brackets and modern era completeness."""
import pytest

from bot.analytics.rules.playoffs_history import (
    CURATED_PLAYOFFS_SERIES,
    build_playoffs_summary,
)
from bot.presentation.grid_formatter import format_playoffs_summary_view
from bot.schemas.archive import PlayoffsSeriesEntryDTO, SeasonPlayoffsSummaryDTO


def test_playoffs_2018_19_all_four_rounds_present_without_missing_notice():
    """Verify season 2018-19 contains complete series for all 4 rounds without 'Нет данных для раунда'."""
    summary = build_playoffs_summary("2018-19", "Toronto Raptors", "Golden State Warriors", "4-2")
    assert len(summary.series) == 15

    for rf in ("finals", "conf_finals", "semis", "round1"):
        rendered = format_playoffs_summary_view(summary, round_filter=rf)
        assert "Нет данных для раунда" not in rendered
        assert "<pre>" in rendered


def test_playoffs_2018_19_first_round_and_semifinals_series():
    """Verify reference series for 1st round and conference semifinals in 2018-19."""
    summary = build_playoffs_summary("2018-19", "Toronto Raptors", "Golden State Warriors", "4-2")
    r1_view = format_playoffs_summary_view(summary, round_filter="round1")
    semis_view = format_playoffs_summary_view(summary, round_filter="semis")

    # Round 1 series
    assert "MIL  4-0  DET" in r1_view
    assert "TOR  4-1  ORL" in r1_view
    assert "PHI  4-1  BKN" in r1_view
    assert "BOS  4-0  IND" in r1_view
    assert "GSW  4-2  LAC" in r1_view
    assert "DEN  4-3  SAS" in r1_view
    assert "POR  4-1  OKC" in r1_view
    assert "HOU  4-1  UTA" in r1_view

    # Semifinals series
    assert "MIL  4-1  BOS" in semis_view
    assert "TOR  4-3  PHI" in semis_view
    assert "GSW  4-2  HOU" in semis_view
    assert "POR  4-3  DEN" in semis_view


def test_playoffs_2018_19_conference_finals_and_nba_finals():
    """Verify reference series for conference finals and NBA Finals in 2018-19."""
    summary = build_playoffs_summary("2018-19", "Toronto Raptors", "Golden State Warriors", "4-2")
    cf_view = format_playoffs_summary_view(summary, round_filter="conf_finals")
    fin_view = format_playoffs_summary_view(summary, round_filter="finals")

    assert "TOR  4-2  MIL" in cf_view
    assert "GSW  4-0  POR" in cf_view
    assert "TOR  4-2  GSW" in fin_view


def test_playoffs_no_missing_notice_for_modern_era_seasons():
    """Verify that verified modern era seasons (1984–2024) have no missing notice for any of the 4 rounds."""
    verified_seasons = [
        ("1984-85", "Los Angeles Lakers", "Boston Celtics", "4-2"),
        ("1989-90", "Detroit Pistons", "Portland Trail Blazers", "4-1"),
        ("1995-96", "Chicago Bulls", "Seattle SuperSonics", "4-2"),
        ("2015-16", "Cleveland Cavaliers", "Golden State Warriors", "4-3"),
        ("2017-18", "Golden State Warriors", "Cleveland Cavaliers", "4-0"),
        ("2018-19", "Toronto Raptors", "Golden State Warriors", "4-2"),
        ("2023-24", "Boston Celtics", "Dallas Mavericks", "4-1"),
    ]

    for season_id, champ, runner, score in verified_seasons:
        summary = build_playoffs_summary(season_id, champ, runner, score)
        assert len(summary.series) >= 14, f"Season {season_id} had insufficient series ({len(summary.series)})"
        for rf in ("finals", "conf_finals", "semis", "round1"):
            rendered = format_playoffs_summary_view(summary, round_filter=rf)
            assert "Нет данных для раунда" not in rendered, f"Failed for season {season_id} round {rf}"

    # Verify unrecorded modern season follows Honest Archive: strictly 0 synthetic series and neutral banner
    unrecorded = build_playoffs_summary("1992-93", "Chicago Bulls", "Phoenix Suns", "4-2")
    assert len(unrecorded.series) == 0
    view = format_playoffs_summary_view(unrecorded)
    assert "находятся в архиве лиги" in view


def test_playoffs_curated_registry_includes_key_modern_seasons():
    """Verify that CURATED_PLAYOFFS_SERIES contains complete 15-series brackets for iconic seasons."""
    for s_id in ("1995-96", "2015-16", "2017-18", "2018-19", "2023-24"):
        assert s_id in CURATED_PLAYOFFS_SERIES
        series = CURATED_PLAYOFFS_SERIES[s_id]
        assert len(series) == 15
        rounds = {s.round_name for s in series}
        assert "Finals" in rounds
        assert "ECF" in rounds
        assert "WCF" in rounds


def test_playoffs_vintage_pre_1984_era_preserves_finals_and_notice_for_unrecorded_rounds():
    """Verify that vintage seasons before 16-team era (e.g. 1969-70) generate complete historical brackets without missing rounds."""
    summary = build_playoffs_summary("1969-70", "New York Knicks", "Los Angeles Lakers", "4-3")
    assert len(summary.series) >= 1
    assert any(s.round_name == "Finals" for s in summary.series)

    finals_view = format_playoffs_summary_view(summary, round_filter="finals")
    assert "NYK" in finals_view and "LAL" in finals_view

    r1_view = format_playoffs_summary_view(summary, round_filter="round1")
    assert "Нет данных для раунда" not in r1_view
    assert "E-R1" in r1_view or "W-R1" in r1_view

    # Verify that an artificially empty early round still displays notice
    empty_summary = SeasonPlayoffsSummaryDTO(
        season="1969-70",
        champion="New York Knicks",
        finals_score="4-3",
        series=[PlayoffsSeriesEntryDTO(round_name="Finals", team_1="NYK", team_2="LAL", score="4-3", winner="NYK")],
    )
    empty_r1_view = format_playoffs_summary_view(empty_summary, round_filter="round1")
    assert "Нет данных для раунда" in empty_r1_view
