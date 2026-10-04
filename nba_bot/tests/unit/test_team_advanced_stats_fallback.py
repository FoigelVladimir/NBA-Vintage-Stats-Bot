"""Unit tests for team advanced stats differentiation, ranks, and preseason fallback screen."""
from unittest.mock import AsyncMock, patch
import pytest

from bot.handlers.team import format_team_stats_text
from bot.schemas.team import LeagueStandingsDTO, TeamAdvancedStatsDTO, TeamStandingEntryDTO
from bot.services.nba_api_adapter import NBAApiAdapter


@pytest.mark.asyncio
async def test_get_team_stats_differentiated_metrics():
    """Verify get_team_stats for BOS, PHI, DET returns different values of ORTG/DRTG/Pace and unique ranks."""
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    bos_stats = await adapter.get_team_stats(1610612738, season="2023-24")
    phi_stats = await adapter.get_team_stats(1610612755, season="2023-24")
    det_stats = await adapter.get_team_stats(1610612765, season="2023-24")

    # Verify Pace is differentiated
    assert bos_stats.pace != phi_stats.pace
    assert phi_stats.pace != det_stats.pace
    assert bos_stats.pace != det_stats.pace

    # Verify ORTG is differentiated
    assert bos_stats.ortg != phi_stats.ortg
    assert phi_stats.ortg != det_stats.ortg
    assert bos_stats.ortg != det_stats.ortg

    # Verify DRTG is differentiated
    assert bos_stats.drtg != phi_stats.drtg
    assert phi_stats.drtg != det_stats.drtg
    assert bos_stats.drtg != det_stats.drtg

    # Verify unique ranks
    assert bos_stats.ortg_rank == 1  # Celtics #1 offense
    assert phi_stats.ortg_rank == 14
    assert det_stats.ortg_rank == 27

    assert bos_stats.pace_rank != phi_stats.pace_rank
    assert phi_stats.pace_rank != det_stats.pace_rank

    assert bos_stats.drtg_rank != phi_stats.drtg_rank
    assert phi_stats.drtg_rank != det_stats.drtg_rank


@pytest.mark.asyncio
async def test_get_team_stats_preseason_empty_detection():
    """Verify that when season 2026-27 has 0 regular season games, is_preseason_empty is True."""
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    mock_standings = LeagueStandingsDTO(
        season="2026-27",
        east=[
            TeamStandingEntryDTO(
                team_id=1610612738,
                team_name="Boston Celtics",
                abbreviation="BOS",
                conference="East",
                division="Atlantic",
                rank=1,
                wins=0,
                losses=0,
                win_pct=0.0,
                games_back="-",
                streak="0",
                l10="0-0",
            )
        ],
        west=[],
    )

    with patch.object(adapter, "get_standings", AsyncMock(return_value=mock_standings)):
        stats = await adapter.get_team_stats(1610612738, season="2026-27")
        assert stats.is_preseason_empty is True
        assert stats.season == "2026-27"


def test_format_team_stats_text_preseason_stub():
    """Verify exact monospace 28-character preseason stub when is_preseason_empty=True or stats is None."""
    stats = TeamAdvancedStatsDTO(
        team_id=1610612738,
        team_name="Boston Celtics",
        pace=98.0,
        ortg=122.2,
        drtg=110.6,
        net_rating=11.3,
        pace_rank=20,
        ortg_rank=1,
        drtg_rank=2,
        pts_per_game=120.6,
        opp_pts_per_game=109.2,
        is_preseason_empty=True,
        season="2026-27",
    )

    text = format_team_stats_text("Boston Celtics", stats=stats, season="2026-27")

    assert "📊 <b>Статистика команды: Boston Celtics</b>" in text
    assert "🏀 <i>Сезон NBA 2026-27 (Предсезонка)</i>" in text
    assert "<pre>" in text and "</pre>" in text
    assert "МЕТРИКИ ФОРМИРУЮТСЯ ЛИГОЙ" in text
    assert "Pace (Темп)" in text
    assert "Off. Rating (ORTG)" in text
    assert "Def. Rating (DRTG)" in text
    assert "Net Rating" in text
    assert "Очки (PPG / OPP)" in text
    assert "⏳ <i>Официальные расширенные рейтинги эффективности лиги будут рассчитаны после старта регулярного чемпионата.</i>" in text

    # Verify that the monospace box rows strictly match the exact 28-char specification
    box_lines = [
        line.strip()
        for line in text.split("\n")
        if any(line.strip().startswith(c) for c in ("┌", "│", "├", "└"))
    ]
    assert len(box_lines) == 9
    for line in box_lines:
        assert len(line) == 28, f"Line '{line}' has length {len(line)}, expected 28"


def test_format_team_stats_text_active_season():
    """Verify format_team_stats_text with active stats outputs season slice and differentiated metrics."""
    stats = TeamAdvancedStatsDTO(
        team_id=1610612738,
        team_name="Boston Celtics",
        pace=98.0,
        ortg=122.2,
        drtg=110.6,
        net_rating=11.3,
        pace_rank=20,
        ortg_rank=1,
        drtg_rank=2,
        pts_per_game=120.6,
        opp_pts_per_game=109.2,
        is_preseason_empty=False,
        season="2023-24",
    )

    text = format_team_stats_text("Boston Celtics", stats=stats, season="2023-24")

    assert "📊 <b>Статистика команды: Boston Celtics</b> (Срез: Сезон 2023-24)" in text
    assert "122.2" in text
    assert "(#1)" in text
    assert "110.6" in text
    assert "(#2)" in text
    assert "+11.3" in text
    assert "120.6" in text


def test_all_30_teams_baseline_differentiation():
    """Verify all 30 NBA teams in baseline have differentiated metrics and no mock uniform numbers."""
    from bot.services.nba_api_adapter import OFFICIAL_TEAM_ADVANCED_METRICS_BASELINE

    assert len(OFFICIAL_TEAM_ADVANCED_METRICS_BASELINE) == 30

    ortgs = [data["ortg"] for data in OFFICIAL_TEAM_ADVANCED_METRICS_BASELINE.values()]
    drtgs = [data["drtg"] for data in OFFICIAL_TEAM_ADVANCED_METRICS_BASELINE.values()]
    paces = [data["pace"] for data in OFFICIAL_TEAM_ADVANCED_METRICS_BASELINE.values()]
    o_ranks = [data["o_rk"] for data in OFFICIAL_TEAM_ADVANCED_METRICS_BASELINE.values()]

    # Ranks must cover 1..30
    assert set(o_ranks) == set(range(1, 31))

    # Boston Celtics check
    bos = OFFICIAL_TEAM_ADVANCED_METRICS_BASELINE[1610612738]
    assert bos["ortg"] == 122.2
    assert bos["o_rk"] == 1
    assert bos["net"] == 11.3

    # Charlotte Hornets check
    cha = OFFICIAL_TEAM_ADVANCED_METRICS_BASELINE[1610612766]
    assert cha["ortg"] == 108.6
    assert cha["drtg"] == 119.2
    assert cha["net"] == -10.6

    # Verify not all clubs have identical pace/ortg/drtg
    assert len(set(ortgs)) >= 25
    assert len(set(drtgs)) >= 25
    assert len(set(paces)) >= 20

