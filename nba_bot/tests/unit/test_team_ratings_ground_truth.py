"""Unit tests for authentic historical team ratings (ORTG/DRTG) ground truth and presentation."""
import pytest
from bot.analytics.rules.team_ratings_history import calculate_historical_team_ratings
from bot.presentation.grid_formatter import format_team_ratings_table
from bot.schemas.team import TeamAdvancedStatsDTO


def test_2010_11_ratings_ground_truth():
    """Verify 2010-11 season authentic ratings:

    - Denver Nuggets (DEN) holds #1 Offensive Rating (ORTG), not Chicago Bulls.
    - Chicago Bulls (CHI) holds #1 Defensive Rating (DRTG).
    - Chicago Bulls is outside top-10 in ORTG.
    """
    ratings = calculate_historical_team_ratings("2010-11")
    assert len(ratings) == 30, f"Expected 30 teams in 2010-11, got {len(ratings)}"

    # Sort descending by ORTG
    by_ortg = sorted(ratings, key=lambda t: -(t.ortg or 0.0))
    top_ortg = by_ortg[0]
    assert top_ortg.team_tri == "DEN" or "Nuggets" in top_ortg.team_name, (
        f"Expected Denver Nuggets #1 in ORTG for 2010-11, got {top_ortg.team_name} ({top_ortg.team_tri})"
    )

    # Chicago Bulls ORTG position
    chi_ortg_idx = next(i for i, t in enumerate(by_ortg, 1) if t.team_tri == "CHI" or "Bulls" in t.team_name)
    assert chi_ortg_idx > 10, f"Expected Chicago Bulls outside top-10 in ORTG for 2010-11, got #{chi_ortg_idx}"

    # Sort ascending by DRTG (lowest is #1 defense)
    by_drtg = sorted(ratings, key=lambda t: (t.drtg or 999.0))
    top_drtg = by_drtg[0]
    assert top_drtg.team_tri == "CHI" or "Bulls" in top_drtg.team_name, (
        f"Expected Chicago Bulls #1 in DRTG for 2010-11, got {top_drtg.team_name} ({top_drtg.team_tri})"
    )


def test_1995_96_ratings_ground_truth():
    """Verify 1995-96 season authentic ratings:

    - Chicago Bulls (CHI) holds #1 Offensive Rating (ORTG).
    - Chicago Bulls holds top-2 in Defensive Rating (DRTG).
    """
    ratings = calculate_historical_team_ratings("1995-96")
    assert len(ratings) >= 28, f"Expected at least 28 teams in 1995-96, got {len(ratings)}"

    # Sort descending by ORTG
    by_ortg = sorted(ratings, key=lambda t: -(t.ortg or 0.0))
    top_ortg = by_ortg[0]
    assert top_ortg.team_tri == "CHI" or "Bulls" in top_ortg.team_name, (
        f"Expected Chicago Bulls #1 in ORTG for 1995-96, got {top_ortg.team_name} ({top_ortg.team_tri})"
    )

    # Sort ascending by DRTG
    by_drtg = sorted(ratings, key=lambda t: (t.drtg or 999.0))
    chi_drtg_idx = next(i for i, t in enumerate(by_drtg, 1) if t.team_tri == "CHI" or "Bulls" in t.team_name)
    assert chi_drtg_idx <= 2, f"Expected Chicago Bulls in top-2 DRTG for 1995-96, got #{chi_drtg_idx}"


def test_dynamic_ranks_sequence_no_jumps():
    """Verify dynamic sequential ranks #1..#10 without jumps or desync."""
    ratings = calculate_historical_team_ratings("2010-11")
    assert ratings, "Ratings should not be empty"

    # Page 1 (Ranks #1..#10)
    page1_text = format_team_ratings_table(ratings, metric="ortg", page=1, per_page=10, season="2010-11")
    for rk in range(1, 11):
        assert f"#{rk}" in page1_text, f"Rank #{rk} missing on page 1"

    # Page 2 (Ranks #11..#20)
    page2_text = format_team_ratings_table(ratings, metric="ortg", page=2, per_page=10, season="2010-11")
    for rk in range(11, 21):
        assert f"#{rk}" in page2_text, f"Rank #{rk} missing on page 2"


def test_monospace_geometry_line_width():
    """Verify strict monospace geometry <= 28 characters per line inside <pre> block."""
    ratings = calculate_historical_team_ratings("1995-96")
    for metric in ("ortg", "drtg"):
        for page in (1, 2, 3):
            table_html = format_team_ratings_table(ratings, metric=metric, page=page, per_page=10, season="1995-96")
            assert "<pre>" in table_html and "</pre>" in table_html
            pre_content = table_html.split("<pre>")[1].split("</pre>")[0]
            for line in pre_content.strip().split("\n"):
                assert len(line) <= 28, f"Line '{line}' exceeds 28 chars (len={len(line)})"


def test_preseason_2026_27_isolation():
    """Verify 2026-27 preseason has 0 regular season games and returns empty list or stub."""
    ratings = calculate_historical_team_ratings("2026-27")
    assert ratings == [], "2026-27 regular season ratings must be empty during preseason"

    table_stub = format_team_ratings_table([], metric="ortg", season="2026-27")
    assert "Матчи регулярного чемпионата 2026-27 еще не начались" in table_stub or "2026-27" in table_stub
