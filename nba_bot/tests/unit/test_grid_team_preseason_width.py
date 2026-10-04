"""Unit tests verifying strict 28-character monospace geometry of team preseason metrics grid."""
import pytest

from bot.handlers.team import format_team_stats_text
from bot.presentation.grid_formatter import format_team_preseason_metrics_stub
from bot.schemas.team import TeamAdvancedStatsDTO


def test_format_team_preseason_metrics_stub_strict_28_characters():
    """Verify that every line of format_team_preseason_metrics_stub is exactly 28 characters wide."""
    stub = format_team_preseason_metrics_stub(width=28)
    lines = stub.splitlines()

    assert len(lines) == 9
    assert lines[0] == "┌──────────────────────────┐"
    assert lines[1] == "│МЕТРИКИ ФОРМИРУЮТСЯ ЛИГОЙ │"
    assert lines[2] == "├──────────────────────────┤"
    assert lines[3] == "│ Pace (Темп)            — │"
    assert lines[4] == "│ Off. Rating (ORTG)     — │"
    assert lines[5] == "│ Def. Rating (DRTG)     — │"
    assert lines[6] == "│ Net Rating             — │"
    assert lines[7] == "│ Очки (PPG / OPP)       — │"
    assert lines[8] == "└──────────────────────────┘"

    for idx, line in enumerate(lines):
        assert len(line) == 28, f"Line {idx} '{line}' length is {len(line)}, expected 28"


def test_format_team_stats_text_preseason_wrapped_in_pre_tag():
    """Verify that format_team_stats_text wraps the preseason block in <pre>...</pre> tags

    and all box lines strictly adhere to 28 characters.
    """
    stats = TeamAdvancedStatsDTO(
        team_id=1610612748,
        team_name="Miami Heat",
        pace=96.9,
        ortg=113.3,
        drtg=111.5,
        net_rating=1.8,
        pace_rank=29,
        ortg_rank=21,
        drtg_rank=5,
        pts_per_game=110.1,
        opp_pts_per_game=108.4,
        is_preseason_empty=True,
        season="2026-27",
    )

    text = format_team_stats_text("Miami Heat", stats=stats, season="2026-27")

    # Must be enclosed in <pre> tag
    assert "<pre>" in text
    assert "</pre>" in text

    # Extract content inside <pre>...</pre>
    start = text.index("<pre>") + len("<pre>")
    end = text.index("</pre>")
    pre_content = text[start:end].strip()

    pre_lines = pre_content.splitlines()
    assert len(pre_lines) == 9

    for idx, line in enumerate(pre_lines):
        assert len(line) == 28, f"Line inside <pre> {idx} '{line}' length is {len(line)}, expected 28"


def test_format_team_stats_text_none_stats_preseason_wrapped_in_pre_tag():
    """Verify that format_team_stats_text with stats=None also produces valid 28-char <pre> block."""
    text = format_team_stats_text("Toronto Raptors", stats=None, season="2026-27")

    assert "<pre>" in text
    assert "</pre>" in text

    start = text.index("<pre>") + len("<pre>")
    end = text.index("</pre>")
    pre_content = text[start:end].strip()

    pre_lines = pre_content.splitlines()
    assert len(pre_lines) == 9

    for idx, line in enumerate(pre_lines):
        assert len(line) == 28, f"Line inside <pre> {idx} '{line}' length is {len(line)}, expected 28"
