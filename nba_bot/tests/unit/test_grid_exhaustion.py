"""Unit tests for Monospace Grid Geometry Exhaustion and Telegram Limit Enforcement.

Validates that standings tables are strictly 28 characters, game log card headers are <= 30
characters under any overtime (1OT-4OT) conditions, and Head-to-Head tables never exceed 30 characters.
"""
import pytest

from bot.handlers.player import format_game_log
from bot.presentation.grid_formatter import (
    MAX_GRID_WIDTH,
    format_game_log_header,
    format_head_to_head_tables,
    format_standings_grid,
    format_standings_table,
)
from bot.schemas.compare import HeadToHeadCompareDTO, PlayerCompareItemDTO
from bot.schemas.ml_features import AIAnalyticsPayloadDTO, OfficialMetricsDTO
from bot.schemas.stats import GameLogEntryDTO, PlayerBioDTO
from bot.schemas.team import TeamStandingEntryDTO


# ------------------------------------------------------------------------------
# 2.A Standings Geometry Exhaustion: Strict == 28 chars
# ------------------------------------------------------------------------------
def test_format_standings_table_exhaustive_extreme_data():
    """Generate extreme pseudo-data for all 30 ranks with extreme streaks, GB, and records."""
    extreme_rows = []
    # Ranks 1 to 30
    for rank in range(1, 31):
        if rank == 1:
            streak = "W19"
            gb = "-"
            w_l = "73-9"
            pct = 73 / 82  # ~0.89024...
        elif rank == 30:
            streak = "L25"
            gb = "65.5"
            w_l = "7-59"
            pct = 7 / 66  # ~0.10606...
        elif rank % 4 == 0:
            streak = f"W{rank}"
            gb = f"{rank * 1.5:.1f}"
            w_l = f"{60 - rank}-{22 + rank}"
            pct = (60 - rank) / 82
        elif rank % 4 == 1:
            streak = f"L{rank}"
            gb = f"{rank * 2.0:.1f}"
            w_l = f"{41 - rank // 2}-{41 + rank // 2}"
            pct = 0.500
        elif rank % 4 == 2:
            streak = "W1"
            gb = "0.5"
            w_l = "40-40"
            pct = 1.0  # 100% edge case
        else:
            streak = "L1"
            gb = "14.0"
            w_l = "0-82"
            pct = 0.0  # 0% edge case

        extreme_rows.append(
            {
                "rank": rank,
                "team": f"T{rank:02d}",
                "w_l": w_l,
                "win_pct": pct,
                "gb": gb,
                "strk": streak,
            }
        )

    table_text = format_standings_table(extreme_rows)
    lines = table_text.split("\n")

    # 1 header + 1 divider + 30 data rows = 32 lines
    assert len(lines) == 32
    for i, line in enumerate(lines):
        assert len(line) == 28, (
            f"Line {i} length mismatch: expected 28, got {len(line)} in '{line}'"
        )


def test_format_standings_grid_dto_extreme_teams():
    """Verify format_standings_grid with TeamStandingEntryDTO objects produces exact 28-char lines."""
    dtos = [
        TeamStandingEntryDTO(
            team_id=1,
            team_name="Golden State Warriors",
            abbreviation="GSW",
            conference="West",
            rank=1,
            wins=73,
            losses=9,
            win_pct=73 / 82,
            games_back="-",
            streak="W19",
            l10="9-1",
        ),
        TeamStandingEntryDTO(
            team_id=2,
            team_name="Chicago Bulls",
            abbreviation="CHI",
            conference="East",
            rank=2,
            wins=72,
            losses=10,
            win_pct=72 / 82,
            games_back="1.0",
            streak="W12",
            l10="8-2",
        ),
        TeamStandingEntryDTO(
            team_id=30,
            team_name="Charlotte Bobcats",
            abbreviation="CHA",
            conference="East",
            rank=30,
            wins=7,
            losses=59,
            win_pct=7 / 66,
            games_back="65.5",
            streak="L25",
            l10="1-9",
        ),
    ]

    rendered = format_standings_grid(dtos)
    for line in rendered.split("\n"):
        assert len(line) == 28, f"Standings grid line '{line}' length is {len(line)}, expected 28"


# ------------------------------------------------------------------------------
# 2.B Match Log Top Line Geometry: Strict <= 30 chars
# ------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "ot_suffix,score,matchup",
    [
        ("1OT", "125-123", "DEN vs. MIN"),
        ("2OT", "138-135", "LAL vs. GSW"),
        ("3OT", "145-143", "BOS vs. MIA"),
        ("4OT", "156-154", "ATL @ CHI"),
        ("2OT", "186-184", "DET vs. DEN"),
    ],
)
def test_match_log_header_geometry_with_overtimes(ot_suffix: str, score: str, matchup: str):
    """Verify that match card top line never exceeds 30 characters with 1OT-4OT and high scores."""
    wl = f"W {score} {ot_suffix}"
    header = format_game_log_header("2024-05-12", matchup, wl)

    assert len(header) <= 30, (
        f"Header '{header}' length ({len(header)}) exceeds 30 chars!"
    )


def test_format_game_log_complete_card_geometry():
    """Verify format_game_log renders 2-line cards where the top line is strictly <= 30 characters."""
    bio = PlayerBioDTO(
        player_id=2544,
        name="LeBron James",
        team_id=1610612747,
        team_name="Los Angeles Lakers",
        team_abbreviation="LAL",
        jersey_number="23",
        position="F",
        height="2.06 m",
        weight="113 kg",
        draft="2003",
        photo_url="",
        is_active=True,
    )

    overtime_entries = [
        GameLogEntryDTO(
            game_id="001",
            game_date="2024-05-12",
            matchup="LAL vs. GSW",
            wl="W 145-143 2OT",
            pts=36,
            reb=12,
            ast=10,
            fg_pct=0.55,
            season_type="Playoffs",
            game_badge="🏆 ПО",
        ),
        GameLogEntryDTO(
            game_id="002",
            game_date="2024-04-14",
            matchup="LAL @ DEN",
            wl="L 138-140 4OT",
            pts=40,
            reb=10,
            ast=9,
            fg_pct=0.48,
            season_type="Playoffs",
            game_badge="🏆 ПО",
        ),
    ]

    rendered = format_game_log(bio, overtime_entries, season_type="Playoffs")
    lines = rendered.split("\n")

    # Find all card header lines starting with '• '
    header_lines = [l for l in lines if l.startswith("• <b>")]
    assert len(header_lines) == 2
    for hl in header_lines:
        # Strip HTML tags
        clean_text = hl.replace("• <b>", "").replace("</b>", "").strip()
        assert len(clean_text) <= 30, f"Card top line '{clean_text}' exceeds 30 chars!"


# ------------------------------------------------------------------------------
# 2.C Head-to-Head Geometry: Strict <= 30 chars
# ------------------------------------------------------------------------------
def test_head_to_head_tables_strict_30_chars_exhaustion():
    """Verify that every line in Head-to-Head basic and efficiency tables is strictly <= 30 characters."""
    p1 = PlayerCompareItemDTO(
        player_id=1628983,
        player_name="Shai Gilgeous-Alexander",
        team_abbreviation="OKC",
        position="G",
        season="2023-24",
        pts=30.1,
        reb=5.5,
        ast=6.2,
        stl=2.0,
        blk=0.9,
        tov=2.2,
        fg_pct=0.535,
        fg3_pct=0.353,
        ft_pct=0.874,
        official_metrics=OfficialMetricsDTO(
            game_score=25.8,
            true_shooting_pct=0.636,
            effective_fg_pct=0.567,
            ast_to_tov_ratio=2.82,
            three_point_attempt_rate=0.176,
            free_throw_attempt_rate=0.435,
            stocks_per_game=2.9,
        ),
    )
    p2 = PlayerCompareItemDTO(
        player_id=203507,
        player_name="Giannis Antetokounmpo",
        team_abbreviation="MIL",
        position="F",
        season="2023-24",
        pts=30.4,
        reb=11.5,
        ast=6.5,
        stl=1.2,
        blk=1.1,
        tov=3.4,
        fg_pct=0.611,
        fg3_pct=0.274,
        ft_pct=0.657,
        official_metrics=OfficialMetricsDTO(
            game_score=26.9,
            true_shooting_pct=0.649,
            effective_fg_pct=0.618,
            ast_to_tov_ratio=1.91,
            three_point_attempt_rate=0.089,
            free_throw_attempt_rate=0.568,
            stocks_per_game=2.3,
        ),
    )

    stub_ai = AIAnalyticsPayloadDTO(
        player_id=1628983,
        season="2023-24",
        is_ai_available=False,
        ai_tactical_summary="AI Analysis Pending",
    )
    dto = HeadToHeadCompareDTO(player_1=p1, player_2=p2, llm_ai_verdict=stub_ai)

    basic_grid, adv_grid = format_head_to_head_tables(dto)

    for line in basic_grid.split("\n"):
        assert len(line) <= MAX_GRID_WIDTH, f"Basic grid line '{line}' exceeds 30 chars (actual: {len(line)})"
        assert len(line) == 30, f"Basic grid line '{line}' should be exactly 30 chars"

    for line in adv_grid.split("\n"):
        assert len(line) <= MAX_GRID_WIDTH, f"Adv grid line '{line}' exceeds 30 chars (actual: {len(line)})"
        assert len(line) == 30, f"Adv grid line '{line}' should be exactly 30 chars"
