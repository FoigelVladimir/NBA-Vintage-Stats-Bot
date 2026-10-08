"""Unit tests for playoffs summary DTOs, brackets, and monospace grid formatting."""
import pytest
from unittest.mock import AsyncMock

from bot.analytics.rules.playoffs_history import build_playoffs_summary
from bot.presentation.grid_formatter import format_playoffs_summary_view
from bot.schemas.archive import PlayoffsSeriesEntryDTO, SeasonPlayoffsSummaryDTO
from bot.services.nba_api_adapter import NBAApiAdapter


def test_playoffs_series_entry_dto_immutability():
    """Verify PlayoffsSeriesEntryDTO has valid fields and is frozen/immutable."""
    entry = PlayoffsSeriesEntryDTO(
        round_name="Finals",
        team_1="CHI",
        team_2="SEA",
        score="4-2",
        winner="CHI",
    )
    assert entry.round_name == "Finals"
    assert entry.team_1 == "CHI"
    assert entry.team_2 == "SEA"
    assert entry.score == "4-2"
    assert entry.winner == "CHI"

    with pytest.raises(Exception):
        entry.score = "4-3"


def test_season_playoffs_summary_dto_immutability():
    """Verify SeasonPlayoffsSummaryDTO contains series list and is immutable."""
    entry = PlayoffsSeriesEntryDTO(round_name="Finals", team_1="CHI", team_2="SEA", score="4-2", winner="CHI")
    summary = SeasonPlayoffsSummaryDTO(
        season="1995-96",
        champion="Chicago Bulls",
        finals_score="4-2",
        series=[entry],
    )
    assert summary.season == "1995-96"
    assert summary.champion == "Chicago Bulls"
    assert summary.finals_score == "4-2"
    assert len(summary.series) == 1

    with pytest.raises(Exception):
        summary.champion = "Seattle SuperSonics"


def test_build_playoffs_summary_curated_1995_96():
    """Verify build_playoffs_summary retrieves curated bracket for 1995-96 with Finals and Conf Finals."""
    summary = build_playoffs_summary("1995-96", "Chicago Bulls", "Seattle SuperSonics", "4-2")
    assert summary.season == "1995-96"
    assert summary.champion == "Chicago Bulls"
    assert len(summary.series) >= 3
    finals = next(entry for entry in summary.series if entry.round_name == 'NBA Finals')
    assert finals.team_1 == "CHI"
    assert finals.team_2 == "SEA"
    assert finals.score == "4-2"
    assert finals.winner == "CHI"


def test_build_playoffs_summary_fallback_generation():
    """Verify uncurated season generates valid Finals entry from champion and runner up, plus historical bracket."""
    summary = build_playoffs_summary("1970-71", "Milwaukee Bucks", "Baltimore Bullets", "4-0")
    assert summary.season == "1970-71"
    assert summary.champion == "Milwaukee Bucks"
    assert len(summary.series) >= 1
    finals = next(entry for entry in summary.series if entry.round_name == 'NBA Finals')
    assert finals.score == "4-0"


def test_format_playoffs_summary_view_strict_30_chars():
    """Verify format_playoffs_summary_view produces monospace grid strictly <= 30 characters per line."""
    summary = build_playoffs_summary("1995-96", "Chicago Bulls", "Seattle SuperSonics", "4-2")
    rendered = format_playoffs_summary_view(summary)

    assert "🏆 <b>СЕТКА ПЛЕЙ-ОФФ: СЕЗОН 1995-96</b>" in rendered
    assert "Chicago Bulls" in rendered

    # Extract lines inside <pre> block
    assert "<pre>" in rendered and "</pre>" in rendered
    pre_content = rendered.split("<pre>")[1].split("</pre>")[0].strip()
    for line in pre_content.splitlines():
        assert len(line) <= 30, f"Line '{line}' exceeds 30 chars (len={len(line)})"


@pytest.mark.asyncio
async def test_nba_api_adapter_playoffs_summary_caching():
    """Verify NBAApiAdapter.get_playoffs_summary permanent caching for completed seasons."""
    adapter = NBAApiAdapter()
    adapter.cache = AsyncMock()
    adapter.cache.get.return_value = None

    summary = await adapter.get_playoffs_summary("1995-96")
    assert summary.season == "1995-96"
    assert summary.champion == "Chicago Bulls"

    adapter.cache.set.assert_called_once()
    args, kwargs = adapter.cache.set.call_args
    assert args[0] == "stats:playoffs:1995-96"
    assert kwargs.get("ttl") is None
