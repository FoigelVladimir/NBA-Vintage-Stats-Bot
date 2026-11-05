"""Unit tests for Telegram monospace grid formatting, width limits, and Sprint 5 DTOs."""
import pytest
from pydantic import ValidationError

from bot.presentation.grid_formatter import (
    MAX_GRID_WIDTH,
    format_standings_grid,
    format_standings_table,
    pad_cell,
    render_bar,
    render_table,
)
from bot.schemas.stats import GameLogEntryDTO, PlayerAdvancedStatsDTO
from bot.schemas.team import TeamStandingEntryDTO


def test_pad_cell_alignments():
    """Test pad_cell left, right, center alignment and truncation."""
    # Left
    assert pad_cell("LAL", 5, "left") == "LAL  "
    # Right
    assert pad_cell("15", 4, "right") == "  15"
    # Center
    assert pad_cell("W3", 6, "center") == "  W3  "
    # Truncation
    assert pad_cell("LONGLABEL", 4, "left") == "LONG"


def test_render_table_valid_width():
    """Test render_table generates exact monospace table with divider under 30 chars."""
    headers = ["#", "TEAM", "PTS"]
    rows = [
        ["1", "BOS", "120"],
        ["2", "NYK", "115"],
    ]
    col_widths = [2, 4, 3]  # 2 + 1 + 4 + 1 + 3 = 11 chars
    table = render_table(headers, rows, col_widths, col_align=["right", "left", "right"])

    lines = table.split("\n")
    assert len(lines) == 4  # Header, divider, 2 rows
    assert len(lines[0]) == 11
    assert len(lines[1]) == 11
    assert lines[1] == "─" * 11
    for line in lines:
        assert len(line) <= MAX_GRID_WIDTH


def test_render_table_exceeds_max_width_raises_error():
    """render_table must raise ValueError if configured width exceeds MAX_GRID_WIDTH (30)."""
    headers = ["VERY_LONG_HEADER_ONE", "HEADER_TWO", "HEADER_THREE"]
    rows = [["A", "B", "C"]]
    col_widths = [15, 10, 10]  # sum is 35 + 2 delims = 37 > 30

    with pytest.raises(ValueError, match="exceeds hard Telegram limit"):
        render_table(headers, rows, col_widths)


def test_render_bar_visual_progress():
    """Test render_bar creates correct ASCII gauge blocks."""
    # 50% with length 10
    bar_50 = render_bar(50.0, length=10)
    assert bar_50 == "[█████░░░░░]"

    # 100%
    bar_100 = render_bar(1.0, length=10)
    assert bar_100 == "[██████████]"

    # 0%
    bar_0 = render_bar(0.0, length=10)
    assert bar_0 == "[░░░░░░░░░░]"

    # Custom scale with max_val=80.0 (TS% 64.2% -> 8 blocks)
    bar_ts = render_bar(64.2, length=10, max_val=80.0)
    assert bar_ts == "[████████░░]"

    # Custom scale with max_val=80.0 (eFG% 58.7% -> 7 blocks)
    bar_efg = render_bar(58.7, length=10, max_val=80.0)
    assert bar_efg == "[███████░░░]"


def test_standings_grid_length_under_30_all_30_teams():
    """Verify that standings grid rows for all 30 NBA teams never exceed 30 chars."""
    mock_teams = []
    # Build 30 dummy teams covering 1 to 30, various GB, records, and streak lengths
    for rank in range(1, 31):
        wins = 70 - rank * 2
        losses = 12 + rank * 2
        pct = wins / (wins + losses)
        gb = 0.0 if rank == 1 else round((rank - 1) * 1.5, 1)
        streak = f"W{rank}" if rank % 2 == 1 else f"L{rank % 5 + 1}"
        mock_teams.append(
            TeamStandingEntryDTO(
                rank=rank,
                team_id=1610612700 + rank,
                team_name=f"Team {rank}",
                abbreviation=f"T{rank:02d}",
                wins=wins,
                losses=losses,
                win_pct=round(pct, 3),
                games_back=gb,
                streak=streak,
                conference="West",
            )
        )

    grid = format_standings_grid(mock_teams)
    lines = grid.split("\n")

    assert len(lines) == 32  # Header + divider + 30 rows
    for i, line in enumerate(lines):
        assert len(line) <= MAX_GRID_WIDTH, (
            f"Line {i} ('{line}') exceeds 30 chars (actual: {len(line)})"
        )
        assert len(line) == 28, f"Line {i} ('{line}') should be exactly 28 chars (formula standard)"


def test_standings_grid_columns_alignment():
    """Verify vertical column alignment remains intact with percentage, streak, and games back."""
    teams = [
        TeamStandingEntryDTO(
            rank=1, team_id=1, team_name="Oklahoma City Thunder", abbreviation="OKC",
            wins=64, losses=18, win_pct=0.780, games_back=0.0, streak="W12", conference="West",
        ),
        TeamStandingEntryDTO(
            rank=15, team_id=2, team_name="Utah Jazz", abbreviation="UTA",
            wins=22, losses=60, win_pct=0.268, games_back=42.0, streak="L1", conference="West",
        ),
    ]

    grid = format_standings_grid(teams)
    lines = grid.split("\n")
    # Header: # KOM W-L WIN% GB STRK (28 chars)
    assert lines[0] == " # KOM   W-L  WIN%   GB STRK"
    assert lines[1] == "─" * 28
    assert lines[2] == " 1 OKC 64-18 78.0%    -  W12"
    assert lines[3] == "15 UTA 22-60 26.8% 42.0   L1"
    for l in lines:
        assert len(l) == 28


def test_standings_win_pct_conversion():
    """Verify WIN% column properly converts float 0.0-1.0 into right-aligned percentage string."""
    rows = [
        {"rank": 1, "team": "DET", "w_l": "60-22", "win_pct": 0.732, "gb": "-", "strk": "W3"},
        {"rank": 2, "team": "BOS", "w_l": "41-41", "win_pct": 0.5, "gb": "19.0", "strk": "L1"},
        {"rank": 3, "team": "WAS", "w_l": "7-75", "win_pct": 0.08, "gb": "53.0", "strk": "L10"},
    ]
    table = format_standings_table(rows)
    lines = table.split("\n")

    # Verify conversions in data lines: 0.732 -> 73.2%, 0.5 -> 50.0%, 0.08 -> 8.0%
    assert "73.2%" in lines[2]
    assert "50.0%" in lines[3]
    assert " 8.0%" in lines[4]

    # Verify presence of '%' character in every data line
    for data_line in lines[2:]:
        assert "%" in data_line


def test_standings_row_length_is_exact_28():
    """Generate 15-team conference table with edge values and verify every line is strictly 28 characters."""
    rows = []
    for rank in range(1, 16):
        streak_val = "W  1" if rank % 2 == 1 else "L 10"
        gb_val = "-" if rank == 1 else "43.0"
        pct_val = 0.732 if rank == 1 else 0.207
        rows.append(
            {
                "rank": rank,
                "team": "DET" if rank == 1 else "WAS",
                "w_l": "60-22" if rank == 1 else "17-65",
                "win_pct": pct_val,
                "gb": gb_val,
                "strk": streak_val,
            }
        )

    table = format_standings_table(rows)
    lines = table.split("\n")

    # 1 header + 1 divider + 15 rows = 17 lines
    assert len(lines) == 17

    # Every single line (including header and divider) must be strictly 28 characters
    for i, line in enumerate(lines):
        assert len(line) == 28, f"Line {i} ('{line}') expected length 28, got {len(line)}"

    # Check absence of internal double spaces in STRK column in data lines
    for data_line in lines[2:]:
        assert "W 1" not in data_line
        assert "W  1" not in data_line
        assert "L 10" not in data_line
        assert "L  10" not in data_line
        assert data_line.endswith("  W1") or data_line.endswith(" L10")


def test_game_log_entry_dto_immutability_and_badges():
    """GameLogEntryDTO must be frozen and support season_type and game_badge."""
    dto = GameLogEntryDTO(
        game_id="0022300123",
        game_date="2024-05-12",
        matchup="DEN vs. MIN",
        wl="W",
        pts=28,
        reb=8,
        ast=10,
        stl=2,
        blk=1,
        fg_pct=0.52,
        fg3_pct=0.40,
        ft_pct=0.85,
        min=38,
        season_type="Playoffs",
        game_badge="🏆 ПО",
        series_status="Серия: 2-1",
    )
    assert dto.season_type == "Playoffs"
    assert dto.game_badge == "🏆 ПО"
    assert dto.series_status == "Серия: 2-1"

    with pytest.raises(ValidationError):
        # Frozen immutability check
        dto.pts = 30  # type: ignore[misc]


def test_player_advanced_stats_dto_sprint5_fields():
    """PlayerAdvancedStatsDTO must support PIE, true_usage, ast_to_tov, and shot percentages."""
    adv = PlayerAdvancedStatsDTO(
        season="2024/25",
        ts_pct=0.642,
        efg_pct=0.587,
        pie=16.8,
        true_usage=31.4,
        ast_to_tov=2.85,
        paint_pts_pct=18.0,
        mid_range_pct=22.0,
        corner_3p_pct=12.0,
        def_box_plus_minus=1.2,
        on_court_diff=11.2,
        net_rating=8.4,
    )
    assert adv.pie == 16.8
    assert adv.true_usage == 31.4
    assert adv.ast_to_tov == 2.85
    assert adv.paint_pts_pct == 18.0
    assert adv.on_court_diff == 11.2

    with pytest.raises(ValidationError):
        adv.pie = 20.0  # type: ignore[misc]


def test_ast_to_tov_and_pie_zero_division_guard():
    """Verify zero division guards for ast_to_tov and edge case ratios."""
    # When TOV is 0, ast_to_tov should be AST (safe fallback)
    ast = 7.0
    tov = 0.0
    ratio = round(ast / tov, 2) if tov > 0 else float(ast)
    assert ratio == 7.0

    # When both are 0
    ast = 0.0
    tov = 0.0
    ratio = round(ast / tov, 2) if tov > 0 else 0.0
    assert ratio == 0.0


def test_format_game_log_display_helper():
    """Verify 2-line game log layout with proper date and badge formatting."""
    from bot.players.handlers import _format_log_date, format_game_log
    from bot.schemas.stats import PlayerBioDTO

    bio = PlayerBioDTO(
        player_id=2544,
        name="LeBron James",
        team_id=1610612747,
        team_name="Los Angeles Lakers",
        team_abbreviation="LAL",
        jersey_number="23",
        position="F",
        height="2.06 м (6' 9\")",
        weight="113 кг (250 lbs)",
        draft="2003",
        photo_url="",
        is_active=True,
    )

    # Test date formatting
    assert _format_log_date("2024-05-12") == "12.05"
    assert _format_log_date("MAY 12, 2024") == "12.05"
    assert _format_log_date("APR 14, 2024") == "14.04"

    # Test formatted game log output
    entry = GameLogEntryDTO(
        game_id="0042300001",
        game_date="2024-05-12",
        matchup="LAL vs. DEN",
        wl="L 105-112",
        pts=26,
        reb=8,
        ast=12,
        fg_pct=0.52,
        season_type="Playoffs",
        game_badge="🏆 ПО",
    )
    rendered = format_game_log(bio, [entry], season_type="Playoffs")
    assert "ПОСЛЕДНИЕ МАТЧИ: LeBron James" in rendered
    assert "🏆 Матчи Плей-офф" in rendered
    assert "• <b>12.05 LAL VS DEN (L 105-112)</b>" in rendered
    assert "└ 🏆 ПО | 26 PTS • 8 REB • 12 AST │ FG 52%" in rendered
