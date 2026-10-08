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
    assert "PHI  4-1  BRK" in r1_view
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

    # Verify genuinely unrecorded season follows Honest Archive: strictly 0 synthetic series and neutral banner
    unrecorded = build_playoffs_summary("1900-01", "Champion", "Runner", "4-0")
    assert len(unrecorded.series) == 0
    view = format_playoffs_summary_view(unrecorded)
    assert "находятся в архиве лиги" in view


def test_playoffs_curated_registry_includes_key_modern_seasons():
    """Verify that CURATED_PLAYOFFS_SERIES contains complete 15-series brackets for iconic seasons."""
    for s_id in ("1995-96", "2015-16", "2017-18", "2018-19", "2023-24"):
        series = build_playoffs_summary(s_id).series
        assert len(series) == 15
        rounds = {s.round_name for s in series}
        from bot.presentation.playoff_stage import describe_stage
        assert {describe_stage(raw, s_id).key for raw in rounds} == {'round1', 'semis', 'conf_finals', 'finals'}


def test_playoffs_vintage_pre_1984_era_preserves_finals_and_notice_for_unrecorded_rounds():
    """Verify that vintage seasons before 16-team era (e.g. 1969-70) generate complete historical brackets without missing rounds."""
    summary = build_playoffs_summary("1969-70", "New York Knicks", "Los Angeles Lakers", "4-3")
    assert len(summary.series) >= 1
    assert any(s.round_name == "NBA Finals" for s in summary.series)

    finals_view = format_playoffs_summary_view(summary, round_filter="finals")
    assert "NYK" in finals_view and "LAL" in finals_view

    r1_view = format_playoffs_summary_view(summary, round_filter="semis")
    assert "Нет данных для раунда" not in r1_view
    assert "Полуфиналы дивизионов" in r1_view
    assert "Восточный дивизион" in r1_view
    assert "Западный дивизион" in r1_view

    # Verify that an artificially empty early round still displays notice
    empty_summary = SeasonPlayoffsSummaryDTO(
        season="1969-70",
        champion="New York Knicks",
        finals_score="4-3",
        series=[PlayoffsSeriesEntryDTO(round_name="Finals", team_1="NYK", team_2="LAL", score="4-3", winner="NYK")],
    )
    empty_r1_view = format_playoffs_summary_view(empty_summary, round_filter="round1")
    assert "Нет данных для раунда" in empty_r1_view


@pytest.mark.parametrize(
    "season_id",
    [
        "1947-48", "1954-55", "1960-61", "1967-68", "1970-71",
        "1974-75", "1976-77", "1979-80", "1983-84", "1987-88",
        "1990-91", "1995-96", "2000-01", "2007-08", "2012-13",
        "2015-16", "2016-17", "2019-20", "2021-22", "2023-24",
    ]
)
def test_playoffs_series_completeness_all_eras(season_id: str):
    """Parametric test verifying completeness of playoff series across all eras (1947–2024)."""
    from tests.fixtures.seed_archive_data import HISTORICAL_SEASONS
    s_info = next((s for s in HISTORICAL_SEASONS if s["season_id"] == season_id), None)
    assert s_info is not None, f"Season {season_id} not found in HISTORICAL_SEASONS"

    champ = s_info.get("champion_name", "Champion")
    runner = s_info.get("runner_up_name", "Runner")
    score = s_info.get("finals_score", "4-0")

    summary = build_playoffs_summary(season_id, champ, runner, score)
    assert len(summary.series) >= 5, f"Season {season_id} has insufficient series ({len(summary.series)})"

    # Default view (active tab Finals) MUST contain finals series and champion
    finals_view = format_playoffs_summary_view(summary, round_filter="finals")
    assert "Нет данных для раунда" not in finals_view
    assert "<pre>" in finals_view
    assert score in finals_view or f"{score[2]}-{score[0]}" in finals_view

    # Verify that rounds actually present in the season do NOT display 'Нет данных для раунда'
    available_slugs = set()
    for s in summary.series:
        name_lower = s.round_name.lower()
        if "final" in name_lower and not any(k in name_lower for k in ("ecf", "wcf", "conf", "edf", "wdf", "division", "дифинал")):
            available_slugs.add("finals")
        if any(k in name_lower for k in ("ecf", "wcf", "conf", "edf", "wdf", "division final", "дифинал")):
            available_slugs.add("conf_finals")
        if any(k in name_lower for k in ("semi", "1/2", "cs")):
            available_slugs.add("semis")
        if any(k in name_lower for k in ("r1", "round 1", "round1", "1-й раунд", "1st")):
            available_slugs.add("round1")

    for slug in available_slugs:
        round_view = format_playoffs_summary_view(summary, round_filter=slug)
        assert "Нет данных для раунда" not in round_view, f"Season {season_id} slug {slug} gave missing notice!"
