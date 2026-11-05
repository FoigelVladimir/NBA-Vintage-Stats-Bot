"""Comparison formatting; compatibility exports live in grid_formatter."""

from typing import Any, Optional

from bot.presentation.formatters.engine import (
    format_pct_val,
    format_plus_minus,
    pad_cell,
    render_table,
)
from bot.schemas.compare import HeadToHeadCompareDTO


def _format_stat_pair(
    val1: Optional[float],
    val2: Optional[float],
    is_pct: bool = False,
    is_rate: bool = False,
    is_ratio: bool = False,
    lower_is_better: bool = False,
    is_plus_minus: bool = False,
    comparable: bool = True,
) -> tuple[str, str]:
    """Format numeric stats and assign green advantage indicator 🟢.

    For TOV, lower values are better. For all other stats, higher values are better.
    Tied values receive no advantage indicator.
    """

    def _fmt(v: Optional[float]) -> str:
        if v is None:
            return " — " if is_plus_minus else "—"
        if is_plus_minus:
            return format_plus_minus(v, placeholder=" — ")
        if is_pct or is_rate:
            return format_pct_val(v).strip()
        elif is_ratio:
            return f"{v:.2f}"
        return f"{v:.1f}"

    s1 = _fmt(val1)
    s2 = _fmt(val2)

    p1_better = False
    p2_better = False
    if comparable and val1 is not None and val2 is not None:
        p1_better = (val1 < val2) if lower_is_better else (val1 > val2)
        p2_better = (val2 < val1) if lower_is_better else (val2 > val1)

    c1 = f"{s1:>5} 🟢" if p1_better else f"{s1:>5}   "
    c2 = f"{s2:>5} 🟢" if p2_better else f"{s2:>5}   "

    return c1, c2


def _get_short_label(name: str) -> str:
    """Extract a compact surname/code for player column headers (<= 7 chars).

    Examples:
        'Kendrick Perkins' -> 'PERKINS'
        'John Stockton' -> 'STOCKT'
        'Victor Wembanyama' -> 'WEMBANY'
        'Giannis Antetokounmpo' -> 'ANTETOK'
    """
    parts = name.strip().split()
    last = parts[-1] if parts else name
    if last.upper() == "STOCKTON":
        return "STOCKT"
    return last[:7].upper()


def format_comparison_cell(
    val: Any, is_better: bool = False, col_width: int = 9
) -> str:
    """Format a single player comparison stat cell with fixed visual width (default 9 chars)."""
    val_str = str(val).strip()
    if is_better:
        content = f"{val_str:>5} 🟢"
    else:
        content = f"{val_str:>5}   "
    return pad_cell(content, col_width, align="right")


def format_comparison_stat_row(
    metric: str,
    val1_str: Any,
    val2_str: Any,
    p1_better: bool = False,
    p2_better: bool = False,
    metric_width: int = 7,
    col_width: int = 9,
    delimiter: str = " ",
) -> str:
    """Format a single stat row for Head-to-Head comparison table strictly <= 28 characters."""
    m_cell = pad_cell(str(metric), metric_width, align="left")
    c1_raw = (
        f"{str(val1_str).strip():>5} 🟢"
        if p1_better
        else f"{str(val1_str).strip():>5}   "
    )
    c2_raw = (
        f"{str(val2_str).strip():>5} 🟢"
        if p2_better
        else f"{str(val2_str).strip():>5}   "
    )
    c1 = pad_cell(c1_raw, col_width, align="right")
    c2 = pad_cell(c2_raw, col_width, align="right")
    row = f"{m_cell}{delimiter}{c1}{delimiter}{c2}"
    if len(row) > 28:
        overflow = len(row) - 28
        m_cell = pad_cell(
            str(metric)[: max(1, metric_width - overflow)],
            max(1, metric_width - overflow),
            align="left",
        )
        row = f"{m_cell}{delimiter}{c1}{delimiter}{c2}"
    return row


def format_head_to_head_tables(compare_dto: HeadToHeadCompareDTO) -> tuple[str, str]:
    """Generate strictly calibrated monospace tables (<= 28 chars/line) for basic and official efficiency stats.

    Columns: МЕТРИКА (7) | P1 (9) | P2 (9). Delimiter: " " -> Exactly 27 characters.

    Returns:
        tuple[str, str]: (basic_stats_grid, official_efficiency_grid).
    """
    p1 = compare_dto.player_1
    p2 = compare_dto.player_2

    col_widths = [7, 9, 9]
    col_align = ["left", "right", "right"]

    p1_lbl = _get_short_label(p1.player_name)
    p2_lbl = _get_short_label(p2.player_name)
    headers = ["МЕТРИКА", p1_lbl, p2_lbl]

    # 1. Basic Boxscore Table
    basic_rows: list[list[str]] = [
        ["PTS", *_format_stat_pair(p1.pts, p2.pts)],
        ["REB", *_format_stat_pair(p1.reb, p2.reb)],
        ["AST", *_format_stat_pair(p1.ast, p2.ast)],
        ["STL", *_format_stat_pair(p1.stl, p2.stl)],
        ["BLK", *_format_stat_pair(p1.blk, p2.blk)],
        ["TOV", *_format_stat_pair(p1.tov, p2.tov, lower_is_better=True)],
        ["FG%", *_format_stat_pair(p1.fg_pct, p2.fg_pct, is_pct=True)],
        ["3P%", *_format_stat_pair(p1.fg3_pct, p2.fg3_pct, is_pct=True)],
        ["FT%", *_format_stat_pair(p1.ft_pct, p2.ft_pct, is_pct=True)],
    ]
    basic_grid = render_table(
        headers,
        _benchmark_rows(basic_rows, compare_dto),
        col_widths,
        col_align=col_align,
        delimiter=" ",
    )

    # 2. Official Efficiency Table
    from bot.schemas.metrics import OfficialMetricsDTO

    m1 = p1.official_metrics or OfficialMetricsDTO()
    m2 = p2.official_metrics or OfficialMetricsDTO()
    adv_rows: list[list[str]] = [
        [
            "TS%",
            *_format_stat_pair(m1.true_shooting_pct, m2.true_shooting_pct, is_pct=True),
        ],
        [
            "eFG%",
            *_format_stat_pair(m1.effective_fg_pct, m2.effective_fg_pct, is_pct=True),
        ],
        ["GmSc", *_format_stat_pair(m1.game_score, m2.game_score)],
        [
            "AST/TO",
            *_format_stat_pair(m1.ast_to_tov_ratio, m2.ast_to_tov_ratio, is_ratio=True),
        ],
        [
            "3PAr",
            *_format_stat_pair(
                m1.three_point_attempt_rate, m2.three_point_attempt_rate, is_pct=True
            ),
        ],
        [
            "FTr",
            *_format_stat_pair(
                m1.free_throw_attempt_rate, m2.free_throw_attempt_rate, is_pct=True
            ),
        ],
        ["Stocks", *_format_stat_pair(m1.stocks_per_game, m2.stocks_per_game)],
    ]
    adv_grid = render_table(
        headers,
        _benchmark_rows(adv_rows, compare_dto),
        col_widths,
        col_align=col_align,
        delimiter=" ",
    )

    return basic_grid, adv_grid


def format_comparison_impact_table(compare_dto: HeadToHeadCompareDTO) -> str:
    """Generate strictly calibrated monospace table (<= 28 chars/line) for USG%, +/-, and On/Off differential.

    Columns: МЕТРИКА (7) | P1 (9) | P2 (9). Delimiter: " " -> Exactly 27 characters.
    """
    p1 = compare_dto.player_1
    p2 = compare_dto.player_2

    col_widths = [7, 9, 9]
    col_align = ["left", "right", "right"]

    p1_lbl = _get_short_label(p1.player_name)
    p2_lbl = _get_short_label(p2.player_name)
    headers = ["МЕТРИКА", p1_lbl, p2_lbl]

    impact_rows: list[list[str]] = [
        ["USG%", *_format_stat_pair(p1.usage_pct, p2.usage_pct, is_pct=True)],
        [
            "+/-",
            *_format_stat_pair(
                p1.plus_minus,
                p2.plus_minus,
                is_plus_minus=True,
                comparable=p1.impact_complete is not False
                and p2.impact_complete is not False,
            ),
        ],
        [
            "On/Off",
            *_format_stat_pair(p1.on_off_diff, p2.on_off_diff, is_plus_minus=True),
        ],
    ]
    return render_table(
        headers,
        _benchmark_rows(impact_rows, compare_dto),
        col_widths,
        col_align=col_align,
        delimiter=" ",
    )


def _benchmark_rows(
    rows: list[list[str]], comparison: HeadToHeadCompareDTO
) -> list[list[str]]:
    """Two compact context rows follow every seasonal metric, without winner marks."""
    if comparison.compare_mode != "season" or not any(
        p.benchmarks for p in (comparison.player_1, comparison.player_2)
    ):
        return rows
    result = []
    for row in rows:
        result.append(row)
        code = {
            "3P%": "3PT%",
            "AST/TO": "AST/TOV",
            "+/-": "± за матч",
            "On/Off": "On/Off Differential",
        }.get(row[0], row[0])
        percent = code in {"FG%", "3PT%", "FT%", "TS%", "eFG%", "3PAr", "FTr"}
        for kind, label in [
            ("league", "Лига"),
            (
                "position",
                f"{comparison.player_1.season_position or '?'}/{comparison.player_2.season_position or '?'}",
            ),
        ]:
            values = []
            for player in (comparison.player_1, comparison.player_2):
                v = player.benchmarks.get(code, {}).get(kind)
                values.append(
                    "—"
                    if v is None
                    else f"{v * (100 if percent else 1):.1f}"
                    + ("%" if percent or code.endswith("%") else "")
                )
            result.append([label, *values])
    return result


def _format_accolade_pair(val1: int | None, val2: int | None) -> tuple[str, str]:
    """Format accolade pair with 🟢 for the higher count; 0 rendered as '—'."""
    if val1 is None or val2 is None:
        return str(val1) if val1 is not None else "—", str(
            val2
        ) if val2 is not None else "—"
    s1 = str(val1)
    s2 = str(val2)
    if val1 > val2 and val1 > 0:
        s1 = f"{s1} 🟢"
    elif val2 > val1 and val2 > 0:
        s2 = f"{s2} 🟢"
    return s1, s2


def format_comparison_accolades_table(compare_dto: HeadToHeadCompareDTO) -> str:
    """Generate strictly calibrated monospace table (<= 28 chars/line) for career accolades comparison.

    Columns: НАГРАДА (10) | P1 (8) | P2 (8). Delimiter: " " -> Exactly 28 characters.
    """
    from bot.services.official_analytics_service import OfficialAnalyticsService

    p1 = compare_dto.player_1
    p2 = compare_dto.player_2

    acc1 = OfficialAnalyticsService.get_player_career_accolades(p1.player_id)
    acc2 = OfficialAnalyticsService.get_player_career_accolades(p2.player_id)

    col_widths = [10, 8, 8]
    col_align = ["left", "right", "right"]

    p1_lbl = _get_short_label(p1.player_name)
    p2_lbl = _get_short_label(p2.player_name)
    headers = ["НАГРАДА", p1_lbl, p2_lbl]

    all_nba_1 = acc1.all_nba_total
    all_nba_2 = acc2.all_nba_total

    rows = [
        [
            "Титулы",
            *_format_accolade_pair(
                len(acc1.championships) if acc1.championships else None,
                len(acc2.championships) if acc2.championships else None,
            ),
        ],
        ["MVP лиги", *_format_accolade_pair(acc1.mvp_count, acc2.mvp_count)],
        [
            "Finals MVP",
            *_format_accolade_pair(acc1.finals_mvp_count, acc2.finals_mvp_count),
        ],
        ["DPOY", *_format_accolade_pair(acc1.dpoy_count, acc2.dpoy_count)],
        ["All-NBA", *_format_accolade_pair(all_nba_1, all_nba_2)],
        [
            "All-Star выборы",
            *_format_accolade_pair(acc1.all_star_selections, acc2.all_star_selections),
        ],
    ]
    return render_table(headers, rows, col_widths, col_align=col_align, delimiter=" ")


def _format_total_pair(val1: Optional[int], val2: Optional[int]) -> tuple[str, str]:
    """Format career totals pair with f"{val:,}" and 🟢 for the leader; None/0 rendered as '—'."""
    s1 = f"{val1:,}" if val1 is not None and val1 > 0 else "—"
    s2 = f"{val2:,}" if val2 is not None and val2 > 0 else "—"
    if val1 is None or val2 is None:
        return s1, s2

    if val1 is not None and val2 is not None and val1 > 0 and val2 > 0:
        if val1 > val2:
            s1 = f"{s1} 🟢"
            s2 = f"{s2}   "
        elif val2 > val1:
            s2 = f"{s2} 🟢"
            s1 = f"{s1}   "
        else:
            s1 = f"{s1}   "
            s2 = f"{s2}   "
    elif val1 is not None and val1 > 0 and (val2 is None or val2 == 0):
        s1 = f"{s1} 🟢"
        s2 = f"{s2}   "
    elif val2 is not None and val2 > 0 and (val1 is None or val1 == 0):
        s2 = f"{s2} 🟢"
        s1 = f"{s1}   "
    else:
        s1 = f"{s1}   "
        s2 = f"{s2}   "

    return s1, s2


def format_comparison_totals_table(
    compare_dto: HeadToHeadCompareDTO, include_header: bool = False
) -> str:
    """Generate strictly calibrated monospace table (<= 28 chars/line) for career totals comparison.

    Columns: Метрика (8) | P1 (9) | P2 (9). Delimiter: " " -> Exactly 28 characters.
    """
    p1 = compare_dto.player_1
    p2 = compare_dto.player_2

    col_widths = [8, 9, 9]
    col_align = ["left", "right", "right"]

    rows = [
        ["Матчи", *_format_total_pair(p1.career_gp, p2.career_gp)],
        ["Очки", *_format_total_pair(p1.career_pts, p2.career_pts)],
        ["Подборы", *_format_total_pair(p1.career_reb, p2.career_reb)],
        ["Передачи", *_format_total_pair(p1.career_ast, p2.career_ast)],
    ]

    p1_lbl = _get_short_label(p1.player_name)
    p2_lbl = _get_short_label(p2.player_name)
    headers = ["ТОТАЛЫ", p1_lbl, p2_lbl] if include_header else None
    return render_table(headers, rows, col_widths, col_align=col_align, delimiter=" ")


def format_head_to_head_grid(compare_dto: HeadToHeadCompareDTO) -> str:
    """Render combined monospace head-to-head grid with strict <= 28 chars limit."""
    basic_table, advanced_table = format_head_to_head_tables(compare_dto)
    impact_table = format_comparison_impact_table(compare_dto)
    accolades_table = format_comparison_accolades_table(compare_dto)
    parts = []
    if (
        compare_dto.compare_mode == "career"
        or compare_dto.player_1.career_gp is not None
        or compare_dto.player_2.career_gp is not None
    ):
        totals_table = format_comparison_totals_table(compare_dto)
        parts.append(totals_table)
    parts.extend([basic_table, advanced_table, impact_table, accolades_table])
    return "\n\n".join(parts)


def format_head_to_head_screen(compare_dto: HeadToHeadCompareDTO) -> str:
    """Render complete Telegram-ready Head-to-Head comparison screen with strict <= 28 monospace tables."""
    p1 = compare_dto.player_1
    p2 = compare_dto.player_2
    mode = getattr(compare_dto, "compare_mode", "career")

    if p1.season and p1.season.lower() not in ("career", "all", "вся карьера"):
        season_header = (
            p1.season if p1.season == p2.season else f"{p1.season} vs {p2.season}"
        )
    else:
        season_header = "КАРЬЕРА"

    basic_table, advanced_table = format_head_to_head_tables(compare_dto)
    impact_table = format_comparison_impact_table(compare_dto)
    accolades_table = format_comparison_accolades_table(compare_dto)

    mode_badge = "🏆 За всю карьеру" if mode == "career" else "🗓 По сезонам"

    lines = [
        f"⚖️ <b>СРАВНЕНИЕ ИГРОКОВ ({season_header})</b>",
        f"<b>{p1.player_name}</b> vs <b>{p2.player_name}</b>",
        f"<i>Режим: {mode_badge}</i>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    ]

    if mode == "career" or p1.career_gp is not None or p2.career_gp is not None:
        totals_table = format_comparison_totals_table(compare_dto)
        lines.extend(
            [
                "📦 <b>Тоталы за карьеру:</b>",
                f"<pre>{totals_table}</pre>",
                "",
            ]
        )

    lines.extend(
        [
            "📊 <b>Базовая статистика:</b>",
            f"<pre>{basic_table}</pre>",
            "",
            "🎯 <b>Официальная эффективность:</b>",
            f"<pre>{advanced_table}</pre>",
            "",
            "📊 <b>Влияние и задействование:</b>",
            (
                f"<pre>{impact_table}</pre>"
                if any(
                    value is not None
                    for player in (p1, p2)
                    for value in (
                        player.usage_pct,
                        player.plus_minus,
                        player.on_off_diff,
                    )
                )
                else "В архиве нет показателей влияния для этих периодов."
            ),
            "",
            *[
                f"{p.player_name}: {p.impact_coverage_note}"
                for p in (p1, p2)
                if p.impact_coverage_note
            ],
            "🏆 <b>Карьерные достижения:</b>",
            f"<pre>{accolades_table}</pre>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        ]
    )
    if compare_dto.compare_mode == "career" and any(
        p.on_off_diff is None for p in (p1, p2)
    ):
        lines.append(
            "Карьерный On/Off не подтверждён. Доступные значения смотрите в сравнении выбранных сезонов."
        )
    if compare_dto.compare_mode == "season" and any(p.benchmarks for p in (p1, p2)):
        lines.append(
            "Лига и позиции — расчётные ориентиры выбранных сезонов по доступным данным; методика в справке."
        )
    return "\n".join(lines)


format_comparison_table = format_head_to_head_screen
