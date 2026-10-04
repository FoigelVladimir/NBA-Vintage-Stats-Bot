"""Ground-truth verification for historical team ratings, dynamic ranks, and geometry."""
import re
import pytest

from bot.analytics.rules.team_ratings_history import calculate_historical_team_ratings
from bot.presentation.grid_formatter import format_team_ratings_table


def test_historical_team_ratings_2010_11_ground_truth():
    """Verify ground truth leaderboards for 2010-11 season:
    Denver Nuggets #1 ORTG, Chicago Bulls #1 DRTG.
    """
    ratings = calculate_historical_team_ratings("2010-11")
    assert len(ratings) == 30

    den = next(x for x in ratings if x.team_abbreviation == "DEN")
    chi = next(x for x in ratings if x.team_abbreviation == "CHI")

    # Denver #1 Offense
    assert den.ortg_rank == 1
    assert den.ortg >= 112.0

    # Chicago #1 Defense
    assert chi.drtg_rank == 1
    assert chi.drtg <= 102.5


def test_historical_team_ratings_1995_96_ground_truth():
    """Verify ground truth leaderboards for 1995-96 72-10 Bulls:
    Bulls #1 in ORTG.
    """
    ratings = calculate_historical_team_ratings("1995-96")
    assert len(ratings) == 29

    chi = next(x for x in ratings if x.team_abbreviation == "CHI")
    assert chi.ortg_rank == 1
    assert chi.net_rating > 12.0


def test_dynamic_ranks_1_to_n_and_width_constraints():
    """Verify format_team_ratings_table assigns dynamic ranks 1..N per page
    and all lines in <pre> block are strictly <= 28 characters.
    """
    ratings = calculate_historical_team_ratings("2010-11")

    # Page 1 (1..10)
    page1_text = format_team_ratings_table(ratings, metric="ortg", page=1, per_page=10)
    lines_p1 = [l for l in page1_text.split("\n") if re.match(r"^\s*\d+\s+[A-Z0-9]{2,4}", l)]
    assert len(lines_p1) == 10
    for idx, l in enumerate(lines_p1, 1):
        assert f"#{idx}" in l

    # Page 2 (11..20)
    page2_text = format_team_ratings_table(ratings, metric="ortg", page=2, per_page=10)
    lines_p2 = [l for l in page2_text.split("\n") if re.match(r"^\s*\d+\s+[A-Z0-9]{2,4}", l)]
    assert len(lines_p2) == 10
    for idx, l in enumerate(lines_p2, 11):
        assert f"#{idx}" in l

    # Check width <= 28 chars for all table lines inside <pre>
    for page_text in (page1_text, page2_text):
        pre_match = re.search(r"<pre>(.*?)</pre>", page_text, re.DOTALL)
        assert pre_match is not None
        pre_lines = pre_match.group(1).strip().split("\n")
        for line in pre_lines:
            assert len(line) <= 28, f"Line exceeds 28 chars ({len(line)}): '{line}'"
