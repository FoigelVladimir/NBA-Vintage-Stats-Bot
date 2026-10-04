"""Unit tests for Head-to-Head Comparison Grid Re-calibration (<= 28 characters limit).

Covers:
- Perkins vs Stockton stress test: single-line header (27-28 chars), no dropped columns, line <= 28 chars.
- Long player surnames: Victor Wembanyama vs Giannis Antetokounmpo.
- Visual alignment of green advantage indicator 🟢 with 3-space padding for losers/ties.
- Verification that all tables are wrapped in <pre>...</pre> tags.
- format_comparison_stat_row strict width validation.
"""

import pytest

from bot.presentation.grid_formatter import (
    _format_stat_pair,
    _get_short_label,
    format_comparison_accolades_table,
    format_comparison_cell,
    format_comparison_impact_table,
    format_comparison_stat_row,
    format_comparison_table,
    format_comparison_totals_table,
    format_head_to_head_grid,
    format_head_to_head_screen,
    format_head_to_head_tables,
    visual_len,
)
from bot.schemas.compare import (
    AIAnalyticsPayloadDTO,
    HeadToHeadCompareDTO,
    OfficialMetricsDTO,
    PlayerCompareItemDTO,
)


@pytest.fixture
def perkins_dto() -> PlayerCompareItemDTO:
    return PlayerCompareItemDTO(
        player_id=2570,
        player_name="Kendrick Perkins",
        team_abbreviation="OKC",
        position="C",
        season="Career",
        pts=5.4,
        reb=5.8,
        ast=1.0,
        stl=0.3,
        blk=1.2,
        tov=1.4,
        fg_pct=0.530,
        fg3_pct=0.000,
        ft_pct=0.594,
        usage_pct=11.2,
        plus_minus=1.8,
        on_off_diff=2.4,
        career_gp=782,
        career_pts=4214,
        career_reb=4561,
        career_ast=809,
        official_metrics=OfficialMetricsDTO(
            game_score=4.9,
            true_shooting_pct=0.548,
            effective_fg_pct=0.530,
            ast_to_tov_ratio=0.71,
            three_point_attempt_rate=0.002,
            free_throw_attempt_rate=0.412,
            stocks_per_game=1.5,
        ),
    )


@pytest.fixture
def stockton_dto() -> PlayerCompareItemDTO:
    return PlayerCompareItemDTO(
        player_id=304,
        player_name="John Stockton",
        team_abbreviation="UTA",
        position="G",
        season="Career",
        pts=13.1,
        reb=2.7,
        ast=10.5,
        stl=2.2,
        blk=0.2,
        tov=2.8,
        fg_pct=0.515,
        fg3_pct=0.384,
        ft_pct=0.826,
        usage_pct=18.9,
        plus_minus=6.5,
        on_off_diff=8.1,
        career_gp=1504,
        career_pts=19711,
        career_reb=4113,
        career_ast=15806,
        official_metrics=OfficialMetricsDTO(
            game_score=15.2,
            true_shooting_pct=0.608,
            effective_fg_pct=0.546,
            ast_to_tov_ratio=3.75,
            three_point_attempt_rate=0.162,
            free_throw_attempt_rate=0.364,
            stocks_per_game=2.4,
        ),
    )


@pytest.fixture
def wembanyama_dto() -> PlayerCompareItemDTO:
    return PlayerCompareItemDTO(
        player_id=1641705,
        player_name="Victor Wembanyama",
        team_abbreviation="SAS",
        position="C",
        season="2023-24",
        pts=21.4,
        reb=10.6,
        ast=3.9,
        stl=1.2,
        blk=3.6,
        tov=3.7,
        fg_pct=0.465,
        fg3_pct=0.325,
        ft_pct=0.796,
        usage_pct=32.2,
        plus_minus=-2.1,
        on_off_diff=5.8,
        career_gp=71,
        career_pts=1522,
        career_reb=755,
        career_ast=274,
        official_metrics=OfficialMetricsDTO(
            game_score=18.9,
            true_shooting_pct=0.565,
            effective_fg_pct=0.518,
            ast_to_tov_ratio=1.05,
            three_point_attempt_rate=0.330,
            free_throw_attempt_rate=0.310,
            stocks_per_game=4.8,
        ),
    )


@pytest.fixture
def antetokounmpo_dto() -> PlayerCompareItemDTO:
    return PlayerCompareItemDTO(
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
        usage_pct=33.8,
        plus_minus=4.8,
        on_off_diff=11.2,
        career_gp=792,
        career_pts=18502,
        career_reb=7732,
        career_ast=3855,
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


def test_perkins_vs_stockton_header_and_width_stress_test(
    perkins_dto: PlayerCompareItemDTO, stockton_dto: PlayerCompareItemDTO
):
    """Stress test Perkins vs Stockton: header must be single line <= 28 chars, no dropped columns."""
    p1_lbl = _get_short_label(perkins_dto.player_name)
    p2_lbl = _get_short_label(stockton_dto.player_name)

    assert p1_lbl == "PERKINS", f"Expected PERKINS, got {p1_lbl}"
    assert p2_lbl == "STOCKT", f"Expected STOCKT, got {p2_lbl}"

    dto = HeadToHeadCompareDTO(
        player_1=perkins_dto,
        player_2=stockton_dto,
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=2570, season="Career"),
        compare_mode="career",
    )

    basic_tbl, adv_tbl = format_head_to_head_tables(dto)
    impact_tbl = format_comparison_impact_table(dto)
    totals_tbl = format_comparison_totals_table(dto)
    accolades_tbl = format_comparison_accolades_table(dto)

    # 1. Header validation for basic table
    header_line = basic_tbl.split("\n")[0]
    assert header_line == "МЕТРИКА   PERKINS    STOCKT", f"Unexpected header format: '{header_line}'"
    assert len(header_line) == 27, f"Expected header length 27, got {len(header_line)}"
    assert "STOCKT" in header_line
    assert "\n" not in header_line

    # 2. Strict <= 28 chars assertion for EVERY line in every rendered table
    for table_name, tbl in [
        ("Basic Table", basic_tbl),
        ("Advanced Table", adv_tbl),
        ("Impact Table", impact_tbl),
        ("Totals Table", totals_tbl),
        ("Accolades Table", accolades_tbl),
    ]:
        for line in tbl.split("\n"):
            assert len(line) <= 28, f"{table_name} line '{line}' exceeds 28 chars (len={len(line)})"

    # 3. Full grid and screen rendering
    grid = format_head_to_head_grid(dto)
    for line in grid.split("\n"):
        assert len(line) <= 28, f"Grid line '{line}' exceeds 28 chars (len={len(line)})"

    screen = format_comparison_table(dto)
    # Check that all preformatted tables in screen are strictly <= 28 chars per line
    for block in screen.split("<pre>")[1:]:
        content = block.split("</pre>")[0]
        for line in content.split("\n"):
            if line.strip():
                assert len(line) <= 28, f"Screen <pre> line '{line}' exceeds 28 chars (len={len(line)})"


def test_long_names_wembanyama_vs_antetokounmpo_stress_test(
    wembanyama_dto: PlayerCompareItemDTO, antetokounmpo_dto: PlayerCompareItemDTO
):
    """Stress test long player surnames: Wembanyama and Antetokounmpo shortened to <= 7 chars."""
    p1_lbl = _get_short_label(wembanyama_dto.player_name)
    p2_lbl = _get_short_label(antetokounmpo_dto.player_name)

    assert p1_lbl == "WEMBANY", f"Expected WEMBANY, got {p1_lbl}"
    assert p2_lbl == "ANTETOK", f"Expected ANTETOK, got {p2_lbl}"

    dto = HeadToHeadCompareDTO(
        player_1=wembanyama_dto,
        player_2=antetokounmpo_dto,
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=1641705, season="2023-24"),
        compare_mode="season",
    )

    basic_tbl, adv_tbl = format_head_to_head_tables(dto)
    impact_tbl = format_comparison_impact_table(dto)
    accolades_tbl = format_comparison_accolades_table(dto)

    # 1. Header validation
    header_line = basic_tbl.split("\n")[0]
    assert header_line == "МЕТРИКА   WEMBANY   ANTETOK", f"Unexpected header: '{header_line}'"
    assert len(header_line) == 27, f"Header length {len(header_line)} != 27"

    # 2. Strict <= 28 assertion
    for tbl in [basic_tbl, adv_tbl, impact_tbl, accolades_tbl]:
        for line in tbl.split("\n"):
            assert len(line) <= 28, f"Line '{line}' exceeds 28 chars (len={len(line)})"

    screen = format_comparison_table(dto)
    for block in screen.split("<pre>")[1:]:
        content = block.split("</pre>")[0]
        for line in content.split("\n"):
            if line.strip():
                assert len(line) <= 28, f"Screen <pre> line '{line}' exceeds 28 chars (len={len(line)})"


def test_advantage_indicator_width_balance():
    """Verify that cell with 🟢 and cell without 🟢 have identical visual monospace width."""
    # Winner cell: f"{val:>5} 🟢" -> 5 + 1 + 2 = 8 visual columns
    # Loser cell:  f"{val:>5}   " -> 5 + 3 = 8 visual columns
    c_win = format_comparison_cell("21.4", is_better=True, col_width=9)
    c_lose = format_comparison_cell("14.5", is_better=False, col_width=9)

    # Visual width must be exactly 9 columns for both
    assert visual_len(c_win) == 9, f"Winner cell visual length {visual_len(c_win)} != 9"
    assert visual_len(c_lose) == 9, f"Loser cell visual length {visual_len(c_lose)} != 9"

    # Python length: winner has 8 chars (1 space pad + 5 chars + 1 space + 1 emoji)
    assert len(c_win) == 8, f"Expected 8 Python chars for winner, got {len(c_win)}"
    # Python length: loser has 9 chars (1 space pad + 5 chars + 3 spaces)
    assert len(c_lose) == 9, f"Expected 9 Python chars for loser, got {len(c_lose)}"


def test_format_comparison_stat_row_geometry():
    """Verify format_comparison_stat_row adheres strictly to <= 28 characters and preserves columns."""
    # Winner on player 1
    r1 = format_comparison_stat_row("PTS", "21.4", "14.5", p1_better=True, p2_better=False)
    assert len(r1) <= 28, f"Row '{r1}' len={len(r1)} > 28"
    assert "PTS" in r1
    assert "21.4" in r1
    assert "14.5" in r1
    assert "🟢" in r1

    # Winner on player 2
    r2 = format_comparison_stat_row("AST", "1.2", "10.5", p1_better=False, p2_better=True)
    assert len(r2) <= 28, f"Row '{r2}' len={len(r2)} > 28"
    assert "10.5" in r2
    assert "🟢" in r2

    # Tied values
    r3 = format_comparison_stat_row("TOV", "2.1", "2.1", p1_better=False, p2_better=False)
    assert len(r3) <= 28, f"Row '{r3}' len={len(r3)} > 28"
    assert "🟢" not in r3

    # Long metric name
    r4 = format_comparison_stat_row("3PT%", "35.3%", "38.4%", p1_better=False, p2_better=True)
    assert len(r4) <= 28, f"Row '{r4}' len={len(r4)} > 28"


def test_comparison_screen_pre_wrapping(perkins_dto: PlayerCompareItemDTO, stockton_dto: PlayerCompareItemDTO):
    """Verify all table sections in format_head_to_head_screen are wrapped in <pre> tags."""
    dto = HeadToHeadCompareDTO(
        player_1=perkins_dto,
        player_2=stockton_dto,
        llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=2570, season="Career"),
        compare_mode="career",
    )
    screen = format_head_to_head_screen(dto)

    assert "📦 <b>Тоталы за карьеру:</b>" in screen
    assert "📊 <b>Базовая статистика:</b>" in screen
    assert "🎯 <b>Официальная эффективность:</b>" in screen
    assert "📊 <b>Влияние и задействование:</b>" in screen
    assert "🏆 <b>Карьерные достижения:</b>" in screen

    # Count <pre> and </pre> tags
    pre_opens = screen.count("<pre>")
    pre_closes = screen.count("</pre>")
    assert pre_opens == 5, f"Expected 5 <pre> tags, got {pre_opens}"
    assert pre_closes == 5, f"Expected 5 </pre> tags, got {pre_closes}"
