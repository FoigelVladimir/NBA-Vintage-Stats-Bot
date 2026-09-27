"""Monospace grid formatter and layout engine complying with Telegram mobile screen width constraints."""
from typing import Optional, Sequence

from bot.schemas.compare import HeadToHeadCompareDTO
from bot.schemas.team import TeamStandingEntryDTO

MAX_GRID_WIDTH = 30  # Hard mobile Telegram limit (iOS/Android)


def pad_cell(text: str, width: int, align: str = "left") -> str:
    """Pad or truncate a table cell string to the exact specified width.

    Args:
        text: Input cell text.
        width: Desired character width.
        align: Alignment mode: 'left', 'right', or 'center'.

    Returns:
        String exactly `width` characters long.
    """
    clean_text = str(text)
    if len(clean_text) > width:
        clean_text = clean_text[:width]

    if align == "right":
        return clean_text.rjust(width)
    elif align == "center":
        return clean_text.center(width)
    return clean_text.ljust(width)


def render_table(
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[int],
    col_align: Optional[list[str]] = None,
    delimiter: str = " ",
) -> str:
    """Render a strict monospace table adhering to the Telegram mobile width limit.

    Args:
        headers: List of column header titles.
        rows: Matrix of row cell values.
        col_widths: Exact widths for each column.
        col_align: Alignment per column ('left', 'right', 'center').
        delimiter: Column separation character (default single space).

    Returns:
        Formatted multi-line monospace string.

    Raises:
        ValueError: If total line width exceeds MAX_GRID_WIDTH (30 characters).
    """
    total_cols = len(col_widths)
    num_delims = max(0, total_cols - 1)
    total_line_width = sum(col_widths) + (len(delimiter) * num_delims)

    if total_line_width > MAX_GRID_WIDTH:
        raise ValueError(
            f"Table line width ({total_line_width}) exceeds hard Telegram limit of {MAX_GRID_WIDTH} characters!"
        )

    alignments = col_align or ["left"] * total_cols

    # Format Header Row
    header_cells = [
        pad_cell(h, col_widths[i], alignments[i]) for i, h in enumerate(headers)
    ]
    header_line = delimiter.join(header_cells)

    # Format Divider
    divider_line = "─" * total_line_width

    # Format Data Rows
    data_lines: list[str] = []
    for r in rows:
        cells = [
            pad_cell(r[i] if i < len(r) else "", col_widths[i], alignments[i])
            for i in range(total_cols)
        ]
        row_str = delimiter.join(cells)
        if len(row_str) > MAX_GRID_WIDTH:
            raise ValueError(f"Rendered row '{row_str}' length ({len(row_str)}) exceeds {MAX_GRID_WIDTH} limit!")
        data_lines.append(row_str)

    return "\n".join([header_line, divider_line] + data_lines)


def format_standings_table(rows: list[dict]) -> str:
    """Format conference standings into strict 28-character monospace table.

    Columns:
        1. Rank (#): 2 chars (right)
        2. Team Code (KOM): 3 chars (left)
        3. Record (W-L): 5 chars (right)
        4. Win % (WIN%): 5 chars (right, e.g. 73.2%)
        5. Games Back (GB): 4 chars (right, e.g. '-' or ' 4.0')
        6. Streak (STRK): 4 chars (right, e.g. '  W3', ' L10')
    Delimiters: 5 single spaces.
    Total width: 2 + 1 + 3 + 1 + 5 + 1 + 5 + 1 + 4 + 1 + 4 = 28 characters.
    """
    headers = f"{'#':>2} {'KOM':<3} {'W-L':>5} {'WIN%':>5} {'GB':>4} {'STRK':>4}"
    divider = "─" * 28
    assert len(headers) == 28, f"Header length mismatch: {len(headers)} != 28"
    assert len(divider) == 28, f"Divider length mismatch: {len(divider)} != 28"

    lines = [headers, divider]
    for r in rows:
        rank_str = f"{r['rank']:>2}"
        team_str = f"{r['team']:<3}"
        wl_str = f"{r['w_l']:>5}"

        pct_val = r["win_pct"] * 100
        if pct_val >= 100.0:
            win_pct_str = " 100%"
        else:
            win_pct_str = f"{pct_val:>4.1f}%"

        gb_val = "-" if r["gb"] in (0, 0.0, "0", "0.0") else r["gb"]
        gb_str = f"{gb_val:>4}"

        raw_strk = str(r["strk"]).replace(" ", "")
        strk_str = f"{raw_strk:>4}"

        row_line = f"{rank_str} {team_str} {wl_str} {win_pct_str} {gb_str} {strk_str}"
        assert len(row_line) == 28, f"Row length mismatch: {len(row_line)} != 28"
        lines.append(row_line)

    return "\n".join(lines)


def format_standings_grid(teams: Sequence[TeamStandingEntryDTO]) -> str:
    """Render the standard 28-character NBA conference standings grid.

    Columns:
        1. Rank (#): 2 chars (right)
        2. Team Code (KOM): 3 chars (left)
        3. Record (W-L): 5 chars (right)
        4. Win % (WIN%): 5 chars (right, e.g. 78.0%)
        5. Games Back (GB): 4 chars (right)
        6. Streak (STRK): 4 chars (right)
    Delimiters: 5 single spaces.
    Total width: 2 + 1 + 3 + 1 + 5 + 1 + 5 + 1 + 4 + 1 + 4 = 28 characters (<= 30).
    """
    rows = [
        {
            "rank": t.rank,
            "team": t.abbreviation[:3],
            "w_l": f"{t.wins}-{t.losses}",
            "win_pct": t.win_pct,
            "gb": str(t.games_back),
            "strk": t.streak,
        }
        for t in teams
    ]
    return format_standings_table(rows)


def render_bar(
    pct: float,
    length: int = 10,
    fill_char: str = "█",
    empty_char: str = "░",
    max_val: Optional[float] = None,
) -> str:
    """Render a graphical progress bar for percentage or gauge values.

    Args:
        pct: Value to render (e.g. 0.0-1.0, 0-100, or raw value).
        length: Total character count of the bar.
        fill_char: Glyph for filled portion.
        empty_char: Glyph for empty portion.
        max_val: Optional maximum value for scale normalization.

    Returns:
        String enclosed in brackets e.g. '[██████░░░░]'.
    """
    if max_val is not None and max_val > 0:
        val = pct / max_val
    else:
        val = pct if pct <= 1.0 else (pct / 100.0)

    clamped = max(0.0, min(1.0, val))
    filled_count = int(round(clamped * length))
    empty_count = max(0, length - filled_count)
    return f"[{fill_char * filled_count}{empty_char * empty_count}]"


def _format_stat_pair(
    val1: float,
    val2: float,
    is_pct: bool = False,
    is_rate: bool = False,
    is_ratio: bool = False,
    lower_is_better: bool = False,
) -> tuple[str, str]:
    """Format numeric stats and assign green advantage indicator 🟢.

    For TOV, lower values are better. For all other stats, higher values are better.
    Tied values receive no advantage indicator.
    """
    p1_better = (val1 < val2) if lower_is_better else (val1 > val2)
    p2_better = (val2 < val1) if lower_is_better else (val2 > val1)

    if is_pct:
        s1 = f"{val1 * 100:.1f}%" if val1 <= 1.0 else f"{val1:.1f}%"
        s2 = f"{val2 * 100:.1f}%" if val2 <= 1.0 else f"{val2:.1f}%"
    elif is_rate:
        s1 = f"{val1:.3f}".lstrip("0") if f"{val1:.3f}".startswith("0") else f"{val1:.3f}"
        s2 = f"{val2:.3f}".lstrip("0") if f"{val2:.3f}".startswith("0") else f"{val2:.3f}"
    elif is_ratio:
        s1 = f"{val1:.2f}"
        s2 = f"{val2:.2f}"
    else:
        s1 = f"{val1:.1f}"
        s2 = f"{val2:.1f}"

    if p1_better:
        s1 = f"{s1} 🟢"
    elif p2_better:
        s2 = f"{s2} 🟢"

    return s1, s2


def _get_short_label(name: str) -> str:
    """Extract a compact surname/code for player column headers."""
    parts = name.strip().split()
    last = parts[-1] if parts else name
    return last[:6].upper()


def format_head_to_head_tables(compare_dto: HeadToHeadCompareDTO) -> tuple[str, str]:
    """Generate strictly validated monospace tables (<= 30 chars/line) for basic and official efficiency stats.

    Returns:
        tuple[str, str]: (basic_stats_grid, official_efficiency_grid).
    """
    p1 = compare_dto.player_1
    p2 = compare_dto.player_2

    col_widths = [10, 9, 9]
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
    basic_grid = render_table(headers, basic_rows, col_widths, col_align=col_align, delimiter=" ")

    # 2. Official Efficiency Table
    m1 = p1.official_metrics
    m2 = p2.official_metrics
    adv_rows: list[list[str]] = [
        ["TS%", *_format_stat_pair(m1.true_shooting_pct, m2.true_shooting_pct, is_pct=True)],
        ["eFG%", *_format_stat_pair(m1.effective_fg_pct, m2.effective_fg_pct, is_pct=True)],
        ["Game Score", *_format_stat_pair(m1.game_score, m2.game_score)],
        ["AST/TOV", *_format_stat_pair(m1.ast_to_tov_ratio, m2.ast_to_tov_ratio, is_ratio=True)],
        ["3PAr", *_format_stat_pair(m1.three_point_attempt_rate, m2.three_point_attempt_rate, is_rate=True)],
        ["FTr", *_format_stat_pair(m1.free_throw_attempt_rate, m2.free_throw_attempt_rate, is_rate=True)],
        ["Stocks", *_format_stat_pair(m1.stocks_per_game, m2.stocks_per_game)],
    ]
    adv_grid = render_table(headers, adv_rows, col_widths, col_align=col_align, delimiter=" ")

    return basic_grid, adv_grid


def format_head_to_head_grid(compare_dto: HeadToHeadCompareDTO) -> str:
    """Render combined monospace head-to-head grid."""
    basic_table, advanced_table = format_head_to_head_tables(compare_dto)
    return f"{basic_table}\n\n{advanced_table}"


def format_head_to_head_screen(compare_dto: HeadToHeadCompareDTO) -> str:
    """Render complete Telegram-ready Head-to-Head comparison screen with strict <= 30 monospace tables."""
    p1 = compare_dto.player_1
    p2 = compare_dto.player_2
    season = p1.season

    basic_table, advanced_table = format_head_to_head_tables(compare_dto)

    lines = [
        f"⚖️ <b>СРАВНЕНИЕ ИГРОКОВ ({season})</b>",
        f"<b>{p1.player_name}</b> vs <b>{p2.player_name}</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "📊 <b>Базовая статистика:</b>",
        f"<pre>{basic_table}</pre>",
        "",
        "🎯 <b>Официальная эффективность:</b>",
        f"<pre>{advanced_table}</pre>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "🧠 <b>НЕЙРОСЕТЕВОЙ АНАЛИЗ (AI LAB)</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "<b>Статус:</b> В разработке (Спринт 6)",
        "<i>Инференс собственной LLM-модели для глубокого скаутинга будет подключен после этапа обучения.</i>",
    ]
    return "\n".join(lines)
