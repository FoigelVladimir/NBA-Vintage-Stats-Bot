"""Unit tests for Box Score monospace grid geometry, player formatting, and pagination."""
import pytest

from bot.presentation.grid_formatter import format_box_score_page
from bot.schemas.scoreboard import BoxScorePlayerItemDTO, TeamBoxScoreDTO


def _make_sample_team(player_count: int = 12) -> TeamBoxScoreDTO:
    """Helper to generate a realistic team box score with starters and bench."""
    starters = [
        BoxScorePlayerItemDTO(player_id=1, player_name="Jayson Tatum", minutes="36", pts=32, reb=8, ast=5, is_starter=True),
        BoxScorePlayerItemDTO(player_id=2, player_name="Jaylen Brown", minutes="34", pts=24, reb=6, ast=3, is_starter=True),
        BoxScorePlayerItemDTO(player_id=3, player_name="Kristaps Porzingis", minutes="28", pts=18, reb=7, ast=1, is_starter=True),
        BoxScorePlayerItemDTO(player_id=4, player_name="Derrick White", minutes="32", pts=14, reb=3, ast=6, is_starter=True),
        BoxScorePlayerItemDTO(player_id=5, player_name="Jrue Holiday", minutes="30", pts=10, reb=4, ast=7, is_starter=True),
    ]
    bench = [
        BoxScorePlayerItemDTO(player_id=6, player_name="Payton Pritchard", minutes="20", pts=12, reb=2, ast=3, is_starter=False),
        BoxScorePlayerItemDTO(player_id=7, player_name="Al Horford", minutes="18", pts=6, reb=5, ast=2, is_starter=False),
        BoxScorePlayerItemDTO(player_id=8, player_name="Sam Hauser", minutes="15", pts=8, reb=1, ast=0, is_starter=False),
        BoxScorePlayerItemDTO(player_id=9, player_name="Luke Kornet", minutes="12", pts=4, reb=4, ast=1, is_starter=False),
        BoxScorePlayerItemDTO(player_id=10, player_name="Dalano Banton", minutes="5", pts=0, reb=0, ast=0, is_starter=False),
        BoxScorePlayerItemDTO(player_id=11, player_name="Jordan Walsh", minutes="DNP", pts=0, reb=0, ast=0, is_dnp=True),
        BoxScorePlayerItemDTO(player_id=12, player_name="Victor Wembanyama", minutes="DNP", pts=0, reb=0, ast=0, is_dnp=True),
    ]
    all_p = starters + bench
    return TeamBoxScoreDTO(
        game_id="0022400001",
        team_id=1610612738,
        team_name="Boston Celtics",
        team_tri="BOS",
        is_home=True,
        total_score=116,
        starters=starters,
        bench=bench[: player_count - 5],
        all_players=all_p[:player_count],
    )


def test_box_score_grid_strict_30_chars_limit():
    """Verify that every single line of the formatted box score is <= 30 characters."""
    team = _make_sample_team(12)
    output = format_box_score_page(team, page=1, per_page=5, width=28)
    for line in output.split("\n"):
        assert len(line) <= 30, f"Line '{line}' exceeds 30 characters (len={len(line)})"


def test_box_score_table_borders_and_exact_28_chars():
    """Verify that with width=28, top, divider, data, and bottom table lines are exactly 28 characters."""
    team = _make_sample_team(5)
    output = format_box_score_page(team, page=1, per_page=5, width=28)
    table_lines = [l for l in output.split("\n") if l.startswith("┌") or l.startswith("│") or l.startswith("├") or l.startswith("└")]

    assert len(table_lines) >= 4
    for line in table_lines:
        assert len(line) == 28, f"Table line '{line}' length is {len(line)}, expected 28"


def test_player_name_shortening_and_truncation():
    """Verify player names format as 'Initial.LastName' truncated to fit column without breaking grid."""
    p_long = BoxScorePlayerItemDTO(
        player_id=99,
        player_name="Victor Wembanyama",
        minutes="30",
        pts=25,
        reb=10,
        ast=4,
        is_starter=True,
    )
    team = TeamBoxScoreDTO(
        game_id="01", team_id=1, team_name="Spurs", team_tri="SAS", is_home=True, total_score=25,
        starters=[p_long], bench=[], all_players=[p_long]
    )
    output = format_box_score_page(team, page=1, per_page=5, width=28)
    assert "V.Wemban" in output or "V.Wemba" in output
    for line in output.split("\n"):
        assert len(line) <= 30


def test_box_score_starters_page_one_content():
    """Verify Page 1 contains starters, their stats, and correct score in header."""
    team = _make_sample_team(12)
    output = format_box_score_page(team, page=1, per_page=5, width=28)

    assert "Boston Celtics (BOS) — 116" in output
    assert "Стр. 1/3" in output
    assert "J.Tatum" in output
    assert "J.Brown" in output
    assert "K.Porzin" in output or "K.Porzing" in output


def test_box_score_bench_and_dnp_page_two():
    """Verify Page 2/3 displays bench players and DNP indicator."""
    team = _make_sample_team(12)
    output_p3 = format_box_score_page(team, page=3, per_page=5, width=28)

    assert "Стр. 3/3" in output_p3
    assert "DNP" in output_p3
    assert "—" in output_p3


def test_empty_team_box_safe_rendering():
    """Verify team with 0 players renders gracefully without IndexError or crash."""
    empty_team = TeamBoxScoreDTO(
        game_id="00", team_id=0, team_name="Empty", team_tri="EMP", is_home=False,
        total_score=0, starters=[], bench=[], all_players=[]
    )
    output = format_box_score_page(empty_team, page=1, per_page=5, width=28)
    assert "Empty (EMP) — 0" in output
    assert "Стр. 1/1" in output
    assert "Состав пуст" in output or "пуст" in output


def test_box_score_width_30_mode():
    """Verify width=30 renders table lines of exactly 30 characters."""
    team = _make_sample_team(5)
    output = format_box_score_page(team, page=1, per_page=5, width=30)
    table_lines = [l for l in output.split("\n") if l.startswith("┌") or l.startswith("│") or l.startswith("├") or l.startswith("└")]

    for line in table_lines:
        assert len(line) == 30, f"Table line '{line}' length is {len(line)}, expected 30"


def test_long_team_name_truncation():
    """Verify long team names are truncated so title line remains <= 30 characters."""
    team = TeamBoxScoreDTO(
        game_id="01",
        team_id=1,
        team_name="Very Long Franchise City Name Extra Long",
        team_tri="VLF",
        is_home=True,
        total_score=125,
        all_players=[],
    )
    output = format_box_score_page(team, page=1, per_page=5, width=28)
    title_line = output.split("\n")[0]
    assert len(title_line) <= 30
    assert "VLF" in title_line
    assert "125" in title_line
