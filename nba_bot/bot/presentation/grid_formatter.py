from datetime import datetime, timedelta, timezone
import math
import re
from typing import Any, Literal, Optional, Sequence


from bot.schemas.archive import (
    AllStarGameFormat,
    AllStarGameSummaryDTO,
    SeasonDraftDTO,
    SeasonPlayoffsSummaryDTO,
)
from bot.schemas.compare import HeadToHeadCompareDTO
from bot.schemas.ml_features import AIAnalyticsPayloadDTO
from bot.schemas.rating import PlayerRatingDTO
from bot.schemas.team import TeamAdvancedStatsDTO, TeamStandingEntryDTO

MAX_GRID_WIDTH = 30  # Hard mobile Telegram limit (iOS/Android)


def visual_len(text: Any) -> int:
    """Calculate visual monospace width, accounting for 2-column wide emojis like 🟢."""
    s = str(text)
    return len(s) + s.count("🟢")


def pad_cell(text: str, width: int, align: str = "left") -> str:
    """Pad or truncate a table cell string to the exact specified visual width.

    Args:
        text: Input cell text.
        width: Desired character width.
        align: Alignment mode: 'left', 'right', or 'center'.

    Returns:
        String with exact visual character width.
    """
    clean_text = str(text)
    v_len = visual_len(clean_text)
    if v_len > width:
        if "🟢" not in clean_text:
            clean_text = clean_text[:width]
            v_len = len(clean_text)
        else:
            while visual_len(clean_text) > width and len(clean_text) > 0:
                clean_text = clean_text[:-1]
            v_len = visual_len(clean_text)

    pad_count = max(0, width - v_len)
    if align == "right":
        return (" " * pad_count) + clean_text
    elif align == "center":
        left_pad = pad_count // 2
        right_pad = pad_count - left_pad
        return (" " * left_pad) + clean_text + (" " * right_pad)
    return clean_text + (" " * pad_count)


def render_table(
    headers: Optional[Sequence[str]],
    rows: list[list[str]],
    col_widths: list[int],
    col_align: Optional[list[str]] = None,
    delimiter: str = " ",
) -> str:
    """Render a strict monospace table adhering to the Telegram mobile width limit.

    Args:
        headers: List of column header titles, or None to omit header/divider.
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

    if headers:
        header_cells = [
            pad_cell(h, col_widths[i], alignments[i]) for i, h in enumerate(headers)
        ]
        header_line = delimiter.join(header_cells)
        divider_line = "─" * total_line_width
        return "\n".join([header_line, divider_line] + data_lines)

    return "\n".join(data_lines)


def format_weight(weight: Any) -> str:
    """Format player weight ensuring clean display without duplicate 'lbs' suffix.

    Examples:
        216 -> "98 кг (216 lbs)"
        "216" -> "98 кг (216 lbs)"
        "98 кг (216 lbs)" -> "98 кг (216 lbs)"
        "98 кг (216 lbs) lbs" -> "98 кг (216 lbs)"
        "216 lbs" -> "98 кг (216 lbs)"
        None / "" / "N/A" -> "N/A"
    """
    if weight is None:
        return "N/A"

    w_str = str(weight).strip()
    if not w_str or w_str in ("None", "N/A", "null", "—"):
        return "N/A"

    # Strip duplicate trailing lbs (e.g. "98 кг (216 lbs) lbs" -> "98 кг (216 lbs)")
    w_str = re.sub(r"\)\s*lbs\b", ")", w_str, flags=re.IGNORECASE).strip()

    # If it's already in the format "XX кг (YY lbs)", return it directly
    if re.search(r"\d+\s*кг\s*\(\d+\s*lbs\)", w_str, flags=re.IGNORECASE):
        return w_str

    # If it's numeric or has "XXX lbs", extract lbs and calculate kg
    digits = re.findall(r"\d+", w_str)
    if digits:
        lbs = int(digits[0])
        kg = int(round(lbs * 0.453592))
        return f"{kg} кг ({lbs} lbs)"

    return w_str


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
    official_order = bool(rows) and all(r.get('rank') is not None for r in rows)
    position_header = '#' if official_order else '№'
    headers = f"{position_header:>2} {'KOM':<3} {'W-L':>5} {'WIN%':>5} {'GB':>4} {'STRK':>4}"
    divider = "─" * 28
    assert len(headers) == 28, f"Header length mismatch: {len(headers)} != 28"
    assert len(divider) == 28, f"Divider length mismatch: {len(divider)} != 28"

    lines = [headers, divider]
    for index, r in enumerate(rows, 1):
        display_position = r['rank'] if official_order else index
        rank_str = f"{str(display_position)[:2]:>2}"
        team_str = f"{str(r['team'])[:3]:<3}"
        wl_str = f"{str(r['w_l'])[:5]:>5}"

        raw_pct = r.get("win_pct")
        if raw_pct is None or (isinstance(raw_pct, (int, float)) and (math.isnan(raw_pct) or math.isinf(raw_pct))):
            win_pct_str = "    —"
        else:
            pct_val = raw_pct * 100.0 if raw_pct <= 1.0 else raw_pct
            if pct_val >= 100.0:
                win_pct_str = " 100%"
            else:
                win_pct_str = f"{pct_val:>4.1f}%"
                if len(win_pct_str) > 5:
                    win_pct_str = win_pct_str[:5]

        raw_gb = r.get("gb")
        rank_raw = r.get("rank")
        is_leader = False
        try:
            if int(str(rank_raw).strip().rstrip(".")) == 1:
                is_leader = True
        except Exception:
            pass

        if is_leader or raw_gb in (0, 0.0, "0", "0.0", "-", None) or str(raw_gb).strip() in ("", "-", "0", "0.0"):
            gb_val = "-"
        else:
            try:
                clean_gb = str(raw_gb).replace("GB", "").strip()
                val = float(clean_gb)
                val = max(0.0, val)
                if val == 0.0:
                    gb_val = "-"
                else:
                    gb_val = f"{val:.1f}"
            except (ValueError, TypeError):
                gb_val = "-"
        gb_str = f"{gb_val[:4]:>4}"

        raw_strk = str(r.get("strk", "N/A")).replace(" ", "")
        strk_str = f"{raw_strk[:4]:>4}"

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
            "w_l": f"{t.wins}-{t.losses}" if t.wins is not None and t.losses is not None else "—",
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


def format_pct_val(
    val: Optional[float],
    precision: int = 1,
    placeholder: str = "—",
    attempts: Optional[int] = None,
    allow_zero_without_attempts: bool = True,
) -> str:
    """Format float percentage value into unified 'XX.X%' string.

    Handles both ratio inputs (0.401 -> '40.1%', 1.50 -> '150.0%', -0.05 -> '-5.0%')
    and percentage inputs (40.1 -> '40.1%').
    Aligns single-digit non-negative percentages with a leading space (e.g. 0.08 -> ' 8.0%').
    Returns placeholder (default '—') if val is None, NaN, or Inf.

    Zero handling semantics:
    - If val == 0.0 and attempts == 0: returns placeholder ('—')
    - If val == 0.0 and attempts is None and not allow_zero_without_attempts: returns placeholder ('—')
    - If val == 0.0 and attempts is not None and attempts > 0: returns ' 0.0%' (missed all shots)
    """
    if val is None:
        return placeholder
    if isinstance(val, (int, float)):
        if math.isnan(val) or math.isinf(val):
            return placeholder

    if val == 0.0:
        if attempts is not None and attempts == 0:
            return placeholder
        if attempts is None and not allow_zero_without_attempts:
            return placeholder

    # If within reasonable ratio bounds [-2.0, 2.0], treat as ratio (0.08 -> 8.0%, 1.50 -> 150.0%, -0.05 -> -5.0%)
    if -2.0 <= val <= 2.0:
        pct_float = val * 100.0
    else:
        pct_float = val

    formatted = f"{pct_float:.{precision}f}%"
    parts = formatted.split(".")
    # Single-digit positive integers (e.g. '0', '8') get a leading space to align with two-digit (e.g. '40')
    if len(parts) > 1 and len(parts[0].strip()) == 1 and not parts[0].strip().startswith("-"):
        return f" {formatted.lstrip()}"
    return formatted


def format_plus_minus(val: Optional[float], placeholder: str = "—") -> str:
    """Format Plus-Minus or Differential value into sign-explicit string (+X.X, -X.X, 0.0, or —)."""
    if val is None:
        return placeholder
    if isinstance(val, (int, float)):
        if math.isnan(val) or math.isinf(val):
            return placeholder
    if abs(val) < 1e-9:
        return "0.0"
    if val > 0:
        return f"+{val:.1f}"
    return f"{val:.1f}"


def format_traded_team_label(team_abbr: str, traded_teams: Optional[list[str]] = None) -> str:
    """Format team label, displaying traded teams sequence for multi-team seasons."""
    if str(team_abbr).upper() == "TOT" and traded_teams:
        joined = "/".join(traded_teams)
        label = f"TOT ({joined})"
        if len(label) > 28:
            return f"TOT ({'/'.join(t[:3] for t in traded_teams)})"[:28]
        return label
    return team_abbr


def format_game_log_header(game_date: str, matchup: str, wl: Optional[str] = None) -> str:
    """Preserve complete opponent names; Telegram wraps long plain text lines."""
    def _clean_date(raw_date: str) -> str:
        if not raw_date:
            return "--.--"
        if len(raw_date) >= 10 and raw_date[4] == "-" and raw_date[7] == "-":
            parts = raw_date.split("-")
            return f"{parts[2][:2]}.{parts[1]}"
        months = {
            "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04",
            "MAY": "05", "JUN": "06", "JUL": "07", "AUG": "08",
            "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
        }
        tokens = raw_date.replace(",", "").split()
        if len(tokens) >= 2 and tokens[0].upper() in months:
            month = months[tokens[0].upper()]
            day = tokens[1].zfill(2)
            return f"{day}.{month}"
        return raw_date[:5]

    dt = _clean_date(game_date)
    import re
    matchup_clean = re.sub(r'\s+(?:vs\.?|@)\s+', ' VS ', matchup, flags=re.IGNORECASE)

    wl_str = f" ({wl})" if wl else ""
    header = f"{dt} {matchup_clean}{wl_str}"
    return header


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


def format_comparison_cell(val: Any, is_better: bool = False, col_width: int = 9) -> str:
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
    c1_raw = f"{str(val1_str).strip():>5} 🟢" if p1_better else f"{str(val1_str).strip():>5}   "
    c2_raw = f"{str(val2_str).strip():>5} 🟢" if p2_better else f"{str(val2_str).strip():>5}   "
    c1 = pad_cell(c1_raw, col_width, align="right")
    c2 = pad_cell(c2_raw, col_width, align="right")
    row = f"{m_cell}{delimiter}{c1}{delimiter}{c2}"
    if len(row) > 28:
        overflow = len(row) - 28
        m_cell = pad_cell(str(metric)[:max(1, metric_width - overflow)], max(1, metric_width - overflow), align="left")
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
    basic_grid = render_table(headers, _benchmark_rows(basic_rows, compare_dto), col_widths, col_align=col_align, delimiter=" ")

    # 2. Official Efficiency Table
    from bot.schemas.compare import OfficialMetricsDTO
    m1 = p1.official_metrics or OfficialMetricsDTO()
    m2 = p2.official_metrics or OfficialMetricsDTO()
    adv_rows: list[list[str]] = [
        ["TS%", *_format_stat_pair(m1.true_shooting_pct, m2.true_shooting_pct, is_pct=True)],
        ["eFG%", *_format_stat_pair(m1.effective_fg_pct, m2.effective_fg_pct, is_pct=True)],
        ["GmSc", *_format_stat_pair(m1.game_score, m2.game_score)],
        ["AST/TO", *_format_stat_pair(m1.ast_to_tov_ratio, m2.ast_to_tov_ratio, is_ratio=True)],
        ["3PAr", *_format_stat_pair(m1.three_point_attempt_rate, m2.three_point_attempt_rate, is_pct=True)],
        ["FTr", *_format_stat_pair(m1.free_throw_attempt_rate, m2.free_throw_attempt_rate, is_pct=True)],
        ["Stocks", *_format_stat_pair(m1.stocks_per_game, m2.stocks_per_game)],
    ]
    adv_grid = render_table(headers, _benchmark_rows(adv_rows, compare_dto), col_widths, col_align=col_align, delimiter=" ")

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
        ["+/-", *_format_stat_pair(p1.plus_minus, p2.plus_minus, is_plus_minus=True, comparable=p1.impact_complete is not False and p2.impact_complete is not False)],
        ["On/Off", *_format_stat_pair(p1.on_off_diff, p2.on_off_diff, is_plus_minus=True)],
    ]
    return render_table(headers, _benchmark_rows(impact_rows, compare_dto), col_widths, col_align=col_align, delimiter=" ")


def _benchmark_rows(rows, comparison):
    """Two compact context rows follow every seasonal metric, without winner marks."""
    if comparison.compare_mode != 'season' or not any(p.benchmarks for p in (comparison.player_1,comparison.player_2)):
        return rows
    result=[]
    for row in rows:
        result.append(row)
        code={'3P%':'3PT%','AST/TO':'AST/TOV','+/-':'± за матч','On/Off':'On/Off Differential'}.get(row[0],row[0])
        percent=code in {'FG%','3PT%','FT%','TS%','eFG%','3PAr','FTr'}
        for kind,label in [('league','Лига'),('position',f'{comparison.player_1.season_position or "?"}/{comparison.player_2.season_position or "?"}')]:
            values=[]
            for player in (comparison.player_1,comparison.player_2):
                v=player.benchmarks.get(code,{}).get(kind)
                values.append('—' if v is None else f'{v*(100 if percent else 1):.1f}'+('%' if percent or code.endswith('%') else ''))
            result.append([label,*values])
    return result


def _format_accolade_pair(val1: int, val2: int) -> tuple[str, str]:
    """Format accolade pair with 🟢 for the higher count; 0 rendered as '—'."""
    if val1 is None or val2 is None:
        return str(val1) if val1 is not None else "—", str(val2) if val2 is not None else "—"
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
        ["Титулы", *_format_accolade_pair(len(acc1.championships) if acc1.championships else None, len(acc2.championships) if acc2.championships else None)],
        ["MVP лиги", *_format_accolade_pair(acc1.mvp_count, acc2.mvp_count)],
        ["Finals MVP", *_format_accolade_pair(acc1.finals_mvp_count, acc2.finals_mvp_count)],
        ["DPOY", *_format_accolade_pair(acc1.dpoy_count, acc2.dpoy_count)],
        ["All-NBA", *_format_accolade_pair(all_nba_1, all_nba_2)],
        ["All-Star выборы", *_format_accolade_pair(acc1.all_star_selections, acc2.all_star_selections)],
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


def format_comparison_totals_table(compare_dto: HeadToHeadCompareDTO, include_header: bool = False) -> str:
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
        season_header = p1.season if p1.season == p2.season else f"{p1.season} vs {p2.season}"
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
        lines.extend([
            "📦 <b>Тоталы за карьеру:</b>",
            f"<pre>{totals_table}</pre>",
            "",
        ])

    lines.extend([
        "📊 <b>Базовая статистика:</b>",
        f"<pre>{basic_table}</pre>",
        "",
        "🎯 <b>Официальная эффективность:</b>",
        f"<pre>{advanced_table}</pre>",
        "",
        "📊 <b>Влияние и задействование:</b>",
        (f"<pre>{impact_table}</pre>" if any(
            value is not None for player in (p1, p2)
            for value in (player.usage_pct, player.plus_minus, player.on_off_diff)
        ) else "В архиве нет показателей влияния для этих периодов."),
        "",
        *[f"{p.player_name}: {p.impact_coverage_note}" for p in (p1,p2) if p.impact_coverage_note],
        "🏆 <b>Карьерные достижения:</b>",
        f"<pre>{accolades_table}</pre>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "ℹ️ Достижения подтверждены в доступных архивах; покрытие может быть неполным.",
    ])
    if compare_dto.compare_mode == 'career' and any(p.on_off_diff is None for p in (p1,p2)):
        lines.append('Карьерный On/Off не подтверждён. Доступные значения смотрите в сравнении выбранных сезонов.')
    if compare_dto.compare_mode == 'season' and any(p.benchmarks for p in (p1,p2)):
        lines.append('Лига и позиции — расчётные ориентиры выбранных сезонов по доступным данным; методика в справке.')
    return "\n".join(lines)


# Public alias for technical specification
format_comparison_table = format_head_to_head_screen


def format_scoreboard_view(scoreboard: Any, date_label: Optional[str] = None) -> str:
    """Format daily scoreboard into monospace view strictly adhering to <= 30 chars per line."""
    date_str = getattr(scoreboard, "date_str", "")
    games = getattr(scoreboard, "games", [])

    has_overnight = False
    for g in games:
        t_msk = getattr(g, "start_time_msk", None)
        if t_msk:
            m = re.match(r"(\d{1,2}):", str(t_msk))
            if m and int(m.group(1)) < 12:
                has_overnight = True
                break
        elif getattr(g, "start_time_utc", None):
            dt_utc = g.start_time_utc
            dt_msk = dt_utc.astimezone(timezone(timedelta(hours=3)))
            if date_str and dt_msk.strftime("%Y-%m-%d") != date_str:
                has_overnight = True
    divider = "─" * 28
    if date_label:
        display_date = date_label
        header_line = f"📅 МАТЧИ {display_date} (МСК)"
        if len(header_line) > 28:
            header_line = header_line[:28]
        lines: list[str] = [header_line, divider]
    elif has_overnight and date_str and len(date_str) == 10 and date_str[4] == "-" and date_str[7] == "-":
        y, m, d = date_str.split("-")
        try:
            dt_et = datetime(int(y), int(m), int(d))
            dt_next = dt_et + timedelta(days=1)
            d_et = f"{d}.{m}"
            d_next = dt_next.strftime("%d.%m")
            title_line = "📅 МАТЧИ ДНЯ"
            header_box = f"│ 📅 {d_et} (НОЧЬ НА {d_next})  │"
            lines: list[str] = [title_line, header_box, divider]
        except Exception:
            lines: list[str] = [f"📅 МАТЧИ {d}.{m} (МСК)", divider]
    elif date_str and len(date_str) == 10 and date_str[4] == "-" and date_str[7] == "-":
        y, m, d = date_str.split("-")
        display_date = f"{d}.{m}"
        header_line = f"📅 МАТЧИ {display_date} (МСК)"
        if len(header_line) > 28:
            header_line = header_line[:28]
        lines: list[str] = [header_line, divider]
    else:
        display_date = date_str or "СЕГОДНЯ"
        header_line = f"📅 МАТЧИ {display_date} (МСК)"
        if len(header_line) > 28:
            header_line = header_line[:28]
        lines: list[str] = [header_line, divider]

    if not games:
        lines.append("В этот день матчей нет.")
        return "\n".join(lines)

    for game in games:
        status = getattr(game, "status", None)
        game_clock = getattr(game, "game_clock", None)
        status_val = status.value if hasattr(status, "value") else str(status or "").lower()

        if status_val == "live":
            clock_text = f" │ {game_clock}" if game_clock else ""
            status_line = f"🟢 LIVE{clock_text}"
        elif status_val == "final":
            ot_text = f" ({game_clock})" if game_clock and "ot" in str(game_clock).lower() else ""
            status_line = f"🏁 FINAL{ot_text}"
        else:
            time_str = getattr(game, "start_time_msk", None) or "00:00 МСК"
            status_line = f"⏳ {time_str}"

        if len(status_line) > 28:
            status_line = status_line[:28]
        lines.append(status_line)

        away_tid = getattr(game, "away_team_id", 0)
        home_tid = getattr(game, "home_team_id", 0)

        away_tri = getattr(game, "away_team_tri", None)
        if not away_tri or away_tri == "AWY":
            from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
            from bot.services.nba_api_adapter import TEAM_ID_TO_ABBR
            away_tri = TEAM_ID_TO_ABBR.get(away_tid) or FranchiseLineageRegistry.get_team_identity(away_tid).abbreviation or "NBA"

        home_tri = getattr(game, "home_team_tri", None)
        if not home_tri or home_tri == "HOM":
            from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
            from bot.services.nba_api_adapter import TEAM_ID_TO_ABBR
            home_tri = TEAM_ID_TO_ABBR.get(home_tid) or FranchiseLineageRegistry.get_team_identity(home_tid).abbreviation or "NBA"

        away_tri = str(away_tri)[:3].upper()
        home_tri = str(home_tri)[:3].upper()
        away_score = getattr(game, "away_score", None)
        home_score = getattr(game, "home_score", None)

        away_str = f"{away_score:>4}" if away_score is not None else "   —"
        home_str = f"{home_score:>4}" if home_score is not None else "   —"

        score_line = f"{away_tri} {away_str}  │  {home_tri} {home_str}"
        if len(score_line) > 28:
            score_line = score_line[:28]
        lines.append(score_line)

        series_note = getattr(game, "series_note", None)
        if series_note:
            note_line = f"└ 🏆 {series_note}"
            if len(note_line) > 28:
                note_line = note_line[:28]
            lines.append(note_line)

        lines.append(divider)

    return "\n".join(lines)


def format_live_scoreboard_header(last_updated: Optional[datetime] = None) -> str:
    """Format monospace live timestamp header for live scoreboards.

    Example: «│ 🟢 LIVE │ Обновлено: HH:MM:SS МСК │»
    """
    if last_updated is None:
        return "│ 🟢 LIVE │ Время данных неизвестно │"
    msk_time = last_updated.astimezone(timezone(timedelta(hours=3))).strftime("%H:%M:%S")
    return f"│ 🟢 LIVE │ Данные: {msk_time} МСК │"


def format_game_linescore_table(game: Any, width: int = 28) -> str:
    """Format game linescore table (quarters & OT) into strict monospace grid adhering to <= 29 chars per line."""
    if not game:
        return ""

    home_periods = list(getattr(game, "home_periods", []) or [])
    away_periods = list(getattr(game, "away_periods", []) or [])
    home_ot = list(getattr(game, "home_ot", []) or [])
    away_ot = list(getattr(game, "away_ot", []) or [])
    status = getattr(game, "status", None)
    home_score = getattr(game, "home_score", None)
    away_score = getattr(game, "away_score", None)

    # If periods contain > 4 items and ot is empty, split them
    if len(home_periods) > 4 and not home_ot:
        home_ot = home_periods[4:]
        home_periods = home_periods[:4]
    if len(away_periods) > 4 and not away_ot:
        away_ot = away_periods[4:]
        away_periods = away_periods[:4]

    # Check if match hasn't started or has no period scores
    total_h_pts = sum(p for p in home_periods if isinstance(p, int)) + sum(p for p in home_ot if isinstance(p, int))
    total_a_pts = sum(p for p in away_periods if isinstance(p, int)) + sum(p for p in away_ot if isinstance(p, int))
    all_empty = (not home_periods and not away_periods)

    is_scheduled = (status == "scheduled" or getattr(status, "value", "") == "scheduled")
    if all_empty or (is_scheduled and (home_score or 0) == 0 and (away_score or 0) == 0 and total_h_pts == 0 and total_a_pts == 0):
        return ""

    has_ot = bool(home_ot or away_ot)

    # Determine current period/quarter for LIVE formatting
    clock_str = str(getattr(game, "game_clock", "") or "").lower()
    is_live = (status == "live" or getattr(status, "value", "") == "live")

    if is_live:
        if "ot" in clock_str:
            curr_q = 5
        elif "q4" in clock_str:
            curr_q = 4
        elif "q3" in clock_str:
            curr_q = 3
        elif "half" in clock_str:
            curr_q = 2
        elif "q2" in clock_str:
            curr_q = 2
        elif "q1" in clock_str:
            curr_q = 1
        else:
            curr_q = max(len(home_periods), len(away_periods), 1)
    else:
        curr_q = 4

    def _fmt_quarter(periods_list: list[int], q_idx: int) -> str:
        if q_idx < len(periods_list):
            val = periods_list[q_idx]
            if val is not None and (val > 0 or not is_live or q_idx < curr_q):
                return str(val).rjust(2)
            elif is_live and q_idx >= curr_q:
                return " —"
            elif val is not None:
                return str(val).rjust(2)
            else:
                return " —"
        else:
            if is_live:
                return " —"
            return " 0"

    a_q = [_fmt_quarter(away_periods, i) for i in range(4)]
    h_q = [_fmt_quarter(home_periods, i) for i in range(4)]

    a_tot_val = away_score if away_score is not None else total_a_pts
    h_tot_val = home_score if home_score is not None else total_h_pts
    a_tot_str = str(a_tot_val).rjust(3)
    h_tot_str = str(h_tot_val).rjust(3)

    away_tid = getattr(game, "away_team_id", 0)
    home_tid = getattr(game, "home_team_id", 0)

    away_tri = getattr(game, "away_team_tri", None)
    if not away_tri or away_tri == "AWY":
        from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
        from bot.services.nba_api_adapter import TEAM_ID_TO_ABBR
        away_tri = TEAM_ID_TO_ABBR.get(away_tid) or FranchiseLineageRegistry.get_team_identity(away_tid).abbreviation or "NBA"

    home_tri = getattr(game, "home_team_tri", None)
    if not home_tri or home_tri == "HOM":
        from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
        from bot.services.nba_api_adapter import TEAM_ID_TO_ABBR
        home_tri = TEAM_ID_TO_ABBR.get(home_tid) or FranchiseLineageRegistry.get_team_identity(home_tid).abbreviation or "NBA"

    away_tri = str(away_tri)[:3].upper()
    home_tri = str(home_tri)[:3].upper()

    if has_ot:
        a_ot_val = sum(away_ot) if away_ot else 0
        h_ot_val = sum(home_ot) if home_ot else 0
        a_ot_str = str(a_ot_val).rjust(2)
        h_ot_str = str(h_ot_val).rjust(2)

        header = "КОМ   1   2   3   4  OT  TOT"
        sep    = "────────────────────────────"
        away_r = f"{away_tri}  {a_q[0]}  {a_q[1]}  {a_q[2]}  {a_q[3]}  {a_ot_str}  {a_tot_str}"
        home_r = f"{home_tri}  {h_q[0]}  {h_q[1]}  {h_q[2]}  {h_q[3]}  {h_ot_str}  {h_tot_str}"
    else:
        header = "КОМ   1   2   3   4  TOT"
        sep    = "────────────────────────"
        away_r = f"{away_tri}  {a_q[0]}  {a_q[1]}  {a_q[2]}  {a_q[3]}  {a_tot_str}"
        home_r = f"{home_tri}  {h_q[0]}  {h_q[1]}  {h_q[2]}  {h_q[3]}  {h_tot_str}"

    lines = [header, sep, away_r, home_r]
    for idx, line in enumerate(lines):
        if len(line) > 29:
            lines[idx] = line[:29]

    return f"<pre>{chr(10).join(lines)}</pre>"


def format_box_score_page(team_box: Any, page: int = 1, per_page: int = 5, width: int = 28) -> str:
    """Format team box score page into strict monospace grid adhering to <= 30 chars per line."""
    tid = getattr(team_box, "team_id", 0)
    team_tri = getattr(team_box, "team_tri", None)
    if not team_tri or team_tri in ("HOM", "AWY"):
        from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
        from bot.services.nba_api_adapter import TEAM_ID_TO_ABBR
        team_tri = TEAM_ID_TO_ABBR.get(tid) or FranchiseLineageRegistry.get_team_identity(tid).abbreviation or "NBA"
    team_tri = str(team_tri)[:3].upper()

    team_name = getattr(team_box, "team_name", None)
    if not team_name or team_name in ("Home Team", "Away Team", "Team"):
        from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
        team_name = FranchiseLineageRegistry.get_team_identity(tid).team_name or team_tri
    total_score = getattr(team_box, "total_score", 0)
    all_players = getattr(team_box, "all_players", []) or []

    total_players = len(all_players)
    total_pages = max(1, math.ceil(total_players / per_page)) if total_players > 0 else 1
    current_page = max(1, min(page, total_pages))

    start_idx = (current_page - 1) * per_page
    end_idx = start_idx + per_page
    page_players = all_players[start_idx:end_idx]

    # Header line: 🏀 {TEAM_NAME} ({TRI}) — {SCORE}
    title_line = f"🏀 {team_name} ({team_tri}) — {total_score}"
    if len(title_line) > 30:
        avail = 30 - len(f"🏀  ({team_tri}) — {total_score}")
        if avail > 4:
            short_tname = team_name[:avail].strip()
            title_line = f"🏀 {short_tname} ({team_tri}) — {total_score}"
        else:
            title_line = title_line[:30]

    # Subtitle line: Состав: {N} игр. │ Стр. {page}/{total_pages}
    meta_line = f"Состав: {total_players} игр. │ Стр. {current_page}/{total_pages}"
    if len(meta_line) > 30:
        meta_line = meta_line[:30]

    # Table geometry
    if width == 28:
        top_border = "┌" + "─" * 26 + "┐"
        table_hdr  = "│ ИГРОК    MIN PTS REB AST │"
        mid_border = "├" + "─" * 26 + "┤"
        bot_border = "└" + "─" * 26 + "┘"
    else:
        top_border = "┌" + "─" * 28 + "┐"
        table_hdr  = "│ ИГРОК     MIN PTS REB AST  │"
        mid_border = "├" + "─" * 28 + "┤"
        bot_border = "└" + "─" * 28 + "┘"

    table_lines = [title_line, meta_line, top_border, table_hdr, mid_border]

    if not page_players:
        empty_inner = pad_cell("Состав пуст", len(top_border) - 4, align="center")
        empty_row = f"│ {empty_inner} │"
        if len(empty_row) > len(top_border):
            empty_row = empty_row[:len(top_border)]
        elif len(empty_row) < len(top_border):
            empty_row = empty_row[:-1] + " " * (len(top_border) - len(empty_row)) + "│"
        table_lines.append(empty_row)
    else:
        for p in page_players:
            p_name = getattr(p, "player_name", "Player")
            p_min = getattr(p, "minutes", "0")
            p_pts = getattr(p, "pts", 0)
            p_reb = getattr(p, "reb", 0)
            p_ast = getattr(p, "ast", 0)
            p_dnp = getattr(p, "is_dnp", False) or str(p_min).upper() == "DNP"

            parts = p_name.strip().split()
            if not parts:
                short_name = "Player"
            elif len(parts) == 1:
                short_name = parts[0]
            else:
                short_name = f"{parts[0][0]}.{parts[-1]}"

            if width == 28:
                name_col = short_name[:8].ljust(8)
                if p_dnp:
                    row_str = f"│ {name_col}  DNP   —   —   — │"
                else:
                    m_str = str(p_min).split(".")[0].split(":")[0].rjust(3)
                    pts_str = str(p_pts).rjust(3)
                    reb_str = str(p_reb).rjust(3)
                    ast_str = str(p_ast).rjust(3)
                    row_str = f"│ {name_col} {m_str} {pts_str} {reb_str} {ast_str} │"
            else:
                name_col = short_name[:10].ljust(10)
                if p_dnp:
                    row_str = f"│ {name_col}DNP   —   —   —  │"
                else:
                    m_str = str(p_min).split(".")[0].split(":")[0].rjust(3)
                    pts_str = str(p_pts).rjust(3)
                    reb_str = str(p_reb).rjust(3)
                    ast_str = str(p_ast).rjust(3)
                    row_str = f"│ {name_col}{m_str} {pts_str} {reb_str} {ast_str}  │"

            table_lines.append(row_str)

    table_lines.append(bot_border)
    return "\n".join(table_lines)


def format_team_preseason_metrics_stub(width: int = 28) -> str:
    """Format strict monospace preseason metrics stub.

    All rows strictly adhere to exact `width` characters (default 28).
    """
    top_border = "┌" + "─" * (width - 2) + "┐"
    mid_border = "├" + "─" * (width - 2) + "┤"
    bot_border = "└" + "─" * (width - 2) + "┘"

    inner_width = width - 2
    hdr_inner = pad_cell("МЕТРИКИ ФОРМИРУЮТСЯ ЛИГОЙ", inner_width, align="center")
    hdr_line = f"│{hdr_inner}│"

    metrics = [
        "Pace (Темп)",
        "Off. Rating (ORTG)",
        "Def. Rating (DRTG)",
        "Net Rating",
        "Очки (PPG / OPP)",
    ]

    lines = [top_border, hdr_line, mid_border]
    for m in metrics:
        avail_text_width = width - 4  # inside '│ ' and ' │'
        lbl_w = avail_text_width - 3  # 3 chars for '  —'
        label_part = pad_cell(m, lbl_w, align="left")
        val_part = pad_cell("—", 3, align="right")
        row = f"│ {label_part}{val_part} │"
        if len(row) > width:
            row = row[:width]
        elif len(row) < width:
            row = row[:-1] + " " * (width - len(row)) + "│"
        lines.append(row)

    lines.append(bot_border)
    return "\n".join(lines)


def format_playoffs_summary_view(
    playoffs_summary: SeasonPlayoffsSummaryDTO,
    round_filter: str = "finals",
) -> str:
    """Render playoff series under one stage heading, grouped by recorded historic side."""
    from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
    from collections import OrderedDict

    from bot.presentation.playoff_stage import describe_stage, stage_title
    round_label = stage_title(round_filter, playoffs_summary.season)

    header_parts = [
        f"🏆 <b>СЕТКА ПЛЕЙ-ОФФ: СЕЗОН {playoffs_summary.season}</b>",
        f"📍 Раунд: <b>{round_label}</b>",
    ]
    if playoffs_summary.champion and playoffs_summary.champion != "TBD":
        champ = f"🥇 Чемпион: <b>{playoffs_summary.champion}</b>"
        if playoffs_summary.finals_score and playoffs_summary.finals_score != "TBD":
            champ += f" (Финал: {playoffs_summary.finals_score})"
        header_parts.append(champ)

    def _resolve_tri(team_str: str) -> str:
        clean = team_str.strip()
        if len(clean) == 3 and clean.isupper():
            return clean
        t_id = FranchiseLineageRegistry.get_team_id_by_name(clean)
        if t_id:
            ident = FranchiseLineageRegistry.get_team_identity(t_id, playoffs_summary.season)
            return ident.abbreviation
        return clean[:3].upper()

    filtered_series = [s for s in playoffs_summary.series
        if round_filter == "all" or describe_stage(s.round_name, playoffs_summary.season).key == round_filter]

    def classify(entry):
        descriptor = describe_stage(entry.round_name, playoffs_summary.season)
        return descriptor.title, descriptor.group, descriptor.order

    group_sections = []
    if round_filter in ("group", "all") and playoffs_summary.group_games:
        group_sections.append("<b>Круговой этап</b>")
        for group in dict.fromkeys(g.group for g in playoffs_summary.group_games):
            group_sections.append(f"<i>{group}</i>")
            game_lines = []
            for game in playoffs_summary.group_games:
                if game.group != group:
                    continue
                result = f"{game.score_1}–{game.score_2}" if game.status == "played" else "отменён"
                game_lines.append(f"{game.date[5:]} {game.team_1} {result} {game.team_2}")
            group_sections.append("<pre>" + "\n".join(game_lines) + "</pre>")
    if not filtered_series and group_sections:
        return "\n".join(header_parts) + "\n\n" + "\n".join(group_sections)
    if not filtered_series:
        header_parts.append(f"\nℹ️ Данные официального протокола за сезон {playoffs_summary.season} находятся в архиве лиги.")
        table = ["┌────────────────────────────┐", f"│ {'Нет данных для раунда':^26} │", "└────────────────────────────┘"]
        return "\n".join(header_parts) + "\n\n<pre>\n" + "\n".join(table) + "\n</pre>"

    stage_groups = OrderedDict()
    for original_index, entry in enumerate(filtered_series):
        stage, group, rank = classify(entry)
        stage_groups.setdefault((rank, stage), OrderedDict()).setdefault(group, []).append((original_index, entry))

    sections = list(group_sections)
    for (rank, stage), groups in sorted(stage_groups.items(), key=lambda item: item[0][0]):
        sections.append(f"<b>{stage}</b>")
        for group, entries in groups.items():
            if group:
                sections.append(f"<i>{group}</i>")
            table_lines = ["┌────────────────────────────┐"]
            for _, entry in entries:
                t1 = _resolve_tri(entry.team_1)
                t2 = _resolve_tri(entry.team_2)
                score = entry.score.strip()
                series_text = f"{t1} (Bye)" if t2 == "BYE" or score.lower() == "bye" else f"{t1}  {score}  {t2}"
                table_lines.append(f"│ {series_text:^26} │"[:30])
            table_lines.append("└────────────────────────────┘")
            sections.append("<pre>\n" + "\n".join(table_lines) + "\n</pre>")

    return "\n".join(header_parts) + "\n\n" + "\n".join(sections)


_DRAFT_ORG_MAP: dict[str, str] = {
    "kentucky": "UK",
    "uconn": "UCN",
    "connecticut": "UCN",
    "duke": "DUK",
    "north carolina": "UNC",
    "g league ignite": "IGN",
    "ignite": "IGN",
    "france": "FRA",
    "australia": "AUS",
    "jl bourg": "FRA",
    "perth": "AUS",
    "purdue": "PUR",
    "colorado": "COL",
    "houston": "HOU",
    "georgetown": "GTN",
    "villanova": "NOVA",
    "syracuse": "SYR",
    "kansas": "KU",
    "marquette": "MQT",
    "rutgers": "RUT",
    "baylor": "BAY",
    "texas": "TEX",
    "byu": "BYU",
    "indiana": "IND",
    "michigan": "MICH",
    "alabama": "ALA",
    "creighton": "CRE",
    "usc": "USC",
}


def _resolve_draft_org(org: str) -> str:
    """Resolve college or overseas club name to recognizable 2-3 char code."""
    clean = str(org).strip()
    if not clean:
        return "---"
    if len(clean) <= 3:
        return clean.upper()
    lower = clean.lower()
    for k, v in _DRAFT_ORG_MAP.items():
        if k in lower:
            return v
    return clean[:3].upper()


def format_draft_page(
    draft: SeasonDraftDTO,
    round_num: int = 1,
    page: int = 1,
    per_page: int = 10,
) -> str:
    """Format draft table for a specific round and page within strict 28-character monospace grid."""
    round_picks = [p for p in draft.picks if (p.round_num or 0) == round_num]
    total_pages = max(1, (len(round_picks) + per_page - 1) // per_page)
    current_page = max(1, min(page, total_pages))

    start_idx = (current_page - 1) * per_page
    end_idx = start_idx + per_page
    page_picks = round_picks[start_idx:end_idx]

    league_label = draft.league or "NBA"
    round_label = f"Раунд {round_num}" if round_num else "Раунд не указан"
    title = f"🎓 <b>ДРАФТ {league_label} {draft.draft_year} ({round_label})</b>"
    if total_pages > 1:
        title += f" │ Стр. {current_page}/{total_pages}"

    table_lines = [
        "┌──────────────────────────┐",
        "│ #  ИГРОК        KOM  КОЛ │",
        "├──────────────────────────┤",
    ]

    if not page_picks:
        table_lines.append(f"│ {'Нет данных':^24} │")
    else:
        for p in page_picks:
            full_name = p.player_name.strip()
            if full_name.lower().startswith("pick #") or full_name.lower().startswith("pick"):
                short_name = full_name
            else:
                parts = full_name.split()
                if len(parts) >= 2 and "." not in parts[0]:
                    short_name = f"{parts[0][0]}.{parts[-1]}"
                else:
                    short_name = full_name
            short_name = short_name[:12]
            team_tri = (p.team_tri or "---")[:3].upper()
            org_str = _resolve_draft_org(p.organization or "")[:3]

            pick_label = str(p.overall_pick) if p.overall_pick is not None else (str(p.round_pick) if p.round_pick is not None else "—")
            row_line = f"│ {pick_label:<2} {short_name:<12} {team_tri:<3}  {org_str:<3} │"
            if len(row_line) > 28:
                row_line = row_line[:27] + "│"
            table_lines.append(row_line)

    table_lines.append("└──────────────────────────┘")

    return f"{title}\n\n<pre>\n" + "\n".join(table_lines) + "\n</pre>"


def format_all_star_summary_view(summary: AllStarGameSummaryDTO, season_id: str) -> str:
    """Format polymorphic NBA All-Star Game summary view for Telegram messages.

    Supports classic 2-team conference format, captain draft, and 3-team / 4-team tournament formats.
    Dynamically renders all participating teams (2, 3, or more), starters, reserves, injury notes,
    tournament bracket, and contest winners.
    """
    if getattr(summary, "status", "") == "asg_upcoming":
        return (
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"⏳ Матч Всех Звёзд сезона {season_id} ещё не состоялся. Составы будут объявлены лигой."
        )

    if getattr(summary, "status", "") == "asg_not_established":
        return (
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "ℹ️ <b>Исторический регламент NBA:</b>\n"
            "ℹ️ Матч Всех Звёзд не проводился: первый в истории All-Star Game состоялся в сезоне 1950–51 (2 марта 1951 г., Бостон)."
        )

    if getattr(summary, "status", "") == "unavailable":
        return (
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "ℹ️ В новой базе пока нет данных для этого сезона."
        )

    if getattr(summary, "status", "") == "asg_cancelled_lockout" or summary.mvp_name == "None (Lockout)":
        return (
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "ℹ️ <b>Исторический регламент NBA:</b>\n"
            "⚠️ Матч Всех Звёзд сезона 1998–99 был отменен ассоциацией из-за локаута НБА."
        )

    format_label = {
        AllStarGameFormat.EAST_VS_WEST: "Классический формат (Восток vs Запад)",
        AllStarGameFormat.CAPTAINS_DRAFT: "Драфт капитанов (Captains Draft / Elam Ending)",
        AllStarGameFormat.TOURNAMENT_4_TEAMS: "Мини-турнир 4 команд (Semifinals + Final)",
        AllStarGameFormat.TOURNAMENT_3_TEAMS: "Круговой турнир 3 команд (Round-Robin) + Финал",
        AllStarGameFormat.UNKNOWN: "Формат ещё не подтверждён",
    }.get(summary.format_type, "All-Star Game")
    if season_id == "2025-26":
        format_label = "Круговой турнир 3 команд (Round-Robin) + Финал"
    elif season_id == "2024-25":
        format_label = "Мини-турнир 4 команд на выбывание до 40 очков"

    lines = [
        f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>",
        f"📋 <b>Формат:</b> {format_label}",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "🏀 <b>Итоговый счет:</b>",
        f"<b>{summary.team_1_name}</b> {summary.team_1_score if summary.team_1_score is not None else '—'} : {summary.team_2_score if summary.team_2_score is not None else '—'} <b>{summary.team_2_name}</b>",
        "",
        f"🏆 <b>MVP Матча Звезд:</b> {summary.mvp_name or 'Нет данных'}",
    ]

    # Tournament bracket block
    if getattr(summary, "tournament_bracket", None):
        lines.append(f"\n📊 <b>Сетка турнира:</b>\n{summary.tournament_bracket}")

    # Weekend contests block
    if getattr(summary, "contest_winners", None):
        lines.append(f"\n🏆 <b>Конкурсы уикенда:</b>\n{summary.contest_winners}")

    # Rosters: loop through all teams in rosters (whether 2, 3, or more)
    if summary.rosters:
        for team_name, roster in summary.rosters.items():
            lines.append(f"\n🌟 <b>Состав {team_name}:</b>")
            if hasattr(roster, "starters") and (roster.starters or roster.reserves or roster.selections or getattr(roster, "injury_replacements", None)):
                if roster.selections:
                    lines.append('👥 <b>Участники:</b>')
                    for p in roster.selections:
                        lines.append(f'• <b>{p.full_name}</b>')
                if roster.starters:
                    title = "⭐️ <b>Стартовая пятерка:</b>" if roster.reserves else "⭐️ <b>Состав:</b>"
                    lines.append(title)
                    for p in roster.starters:
                        pos_str = f" ({p.position})" if p.position else ""
                        pts_str = f" — {p.pts} PTS" if (p.pts is not None and p.pts > 0) else ""
                        lines.append(f"• <b>{p.full_name}</b>{pos_str}{pts_str}")
                if roster.reserves:
                    lines.append("🔄 <b>Резервисты:</b>")
                    for p in roster.reserves:
                        pos_str = f" ({p.position})" if p.position else ""
                        pts_str = f" — {p.pts} PTS" if (p.pts is not None and p.pts > 0) else ""
                        lines.append(f"• <b>{p.full_name}</b>{pos_str}{pts_str}")
                if getattr(roster, "injury_replacements", None):
                    lines.append("🚑 <b>Замена по травме:</b>")
                    for p in roster.injury_replacements:
                        pos_str = f" ({p.position})" if p.position else ""
                        pts_str = f" — {p.pts} PTS" if (p.pts is not None and p.pts > 0) else ""
                        lines.append(f"• <b>{p.full_name}</b>{pos_str}{pts_str}")
                if getattr(roster, "injury_notes", None):
                    lines.append(f"ℹ️ <i>{roster.injury_notes}</i>")
            elif isinstance(roster, list):
                for p in roster:
                    lines.append(f"• {getattr(p, 'full_name', str(p))} ({getattr(p, 'team_name', '')})")
    else:
        lines.append("\nℹ️ <i>В новой базе нет детального протокола этого матча.</i>")

    if getattr(summary, "injury_notes", None):
        lines.append(f"\n🩹 <b>Примечания о травмах:</b>\n{summary.injury_notes}")

    if summary.box_score:
        lines.append("\n📊 <b>Протокол матча (Box Score):</b>")
        for p in summary.box_score:
            three_pt_str = f" | {p.fg3m} 3PM" if (p.fg3m and p.fg3m > 0) else ""
            lines.append(f"• <b>{p.full_name}</b> ({p.team_name}): {p.pts} PTS • {p.reb} REB • {p.ast} AST{three_pt_str}")

    return "\n".join(lines)


def format_team_ratings_preseason_stub(
    metric: Literal["ortg", "drtg"] = "ortg",
    season: str = "2026-27",
) -> str:
    """Format strict monospace preseason metrics screen (<= 28 chars).

    Displays an authentic holding screen when regular season has not started yet.
    """
    season_label = f" • {season}" if season else ""
    title = (
        f"🛡 <b>РЕЙТИНГ ЗАЩИТЫ (DRTG){season_label}</b>"
        if metric == "drtg"
        else f"🎯 <b>РЕЙТИНГ АТАКИ (ORTG){season_label}</b>"
    )
    content = (
        "┌──────────────────────────┐\n"
        "│МЕТРИКИ ФОРМИРУЮТСЯ ЛИГОЙ │\n"
        "├──────────────────────────┤\n"
        "│Официальный расчет        │\n"
        "│ORTG/DRTG начнется        │\n"
        "│со старта регулярного     │\n"
        "│чемпионата.               │\n"
        "└──────────────────────────┘"
    )
    footer = (
        "💡 <i>В предсезонных матчах официальный расчет ORTG/DRTG не ведется. "
        "Рейтинги станут доступны после первого тура регулярного сезона.</i>"
    )
    return f"{title}\n\n<pre>{content}</pre>\n\n{footer}"


def format_team_ratings_table(
    teams: list[TeamAdvancedStatsDTO],
    metric: Literal["ortg", "drtg"],
    page: int = 1,
    per_page: int = 10,
    sync_time: Optional[str] = None,
    is_fallback: bool = False,
    season: Optional[str] = None,
) -> str:
    """Format team offensive or defensive ratings leaderboard into a monospace grid.

    Args:
        teams: Full list of TeamAdvancedStatsDTO for all 30 teams.
        metric: 'ortg' for offensive rating, 'drtg' for defensive rating.
        page: Current 1-based page number (1..3).
        per_page: Teams per page (default 10).
        sync_time: Optional formatted timestamp string of the data snapshot.
        is_fallback: Whether Circuit Breaker fallback / offline snapshot is currently served.
        season: Optional season label (e.g. '1995-96' or '2026-27').

    Returns:
        Formatted HTML text with <pre> grid and explanation footer.
    """
    if not teams or all(getattr(t, "is_preseason_empty", False) for t in teams):
        from bot.services.local_stats_provider import current_season
        period = season or current_season()
        if period < current_season():
            from bot.analytics.metric_availability import historical_ratings_absence
            title = 'РЕЙТИНГ ЗАЩИТЫ (DRTG)' if metric == 'drtg' else 'РЕЙТИНГ АТАКИ (ORTG)'
            return f'📊 <b>{title} · {period}</b>\n\n{historical_ratings_absence(period)}'
        return f'📊 <b>Рейтинги команд ({period})</b>\nПодтвержденные рейтинги текущего сезона пока отсутствуют.'

    season_badge = f" • {season}" if season else ""
    if metric == "drtg":
        # Sort ascending (lower is better for defense: #1 with lowest DRTG)
        sorted_teams = sorted(
            teams,
            key=lambda t: (t.drtg if t.drtg is not None else 999.0),
        )
        title = f"🛡 <b>РЕЙТИНГ ЗАЩИТЫ (DRTG){season_badge}</b>"
        footer = "💡 DRTG — пропущенные очки на 100 владений (меньше = лучше)"
    else:
        # Sort descending (higher is better for offense: #1 with highest ORTG)
        sorted_teams = sorted(
            teams,
            key=lambda t: -(t.ortg if t.ortg is not None else -999.0),
        )
        title = f"🎯 <b>РЕЙТИНГ АТАКИ (ORTG){season_badge}</b>"
        footer = "💡 ORTG — набранные очки на 100 владений (норма ~115.0)"

    total_teams = len(sorted_teams)
    total_pages = max(1, math.ceil(total_teams / per_page)) if total_teams > 0 else 1
    page = max(1, min(page, total_pages))

    start_idx = (page - 1) * per_page
    end_idx = min(start_idx + per_page, total_teams)
    page_teams = sorted_teams[start_idx:end_idx]

    # Monospace table strictly <= 28 chars (25 chars width)
    header = " #   КОМ      RTG    РАНГ"
    divider = "─" * 25
    lines = [header, divider]

    for idx, team in enumerate(page_teams, start=start_idx + 1):
        abbr = (
            getattr(team, "team_abbreviation", None)
            or getattr(team, "team_tri", None)
            or getattr(team, "abbreviation", None)
            or "NBA"
        )[:3].upper()
        if metric == "drtg":
            val = team.drtg if team.drtg is not None else 0.0
        else:
            val = team.ortg if team.ortg is not None else 0.0

        # Absolute rank strictly dynamic by sorted position and pagination:
        # 1st row -> #1, 2nd row -> #2 ... 9th row -> #9, 10th row -> #10
        rank_label = f"#{idx}"
        row = f"{idx:>2}   {abbr:<3}    {val:>5.1f}    {rank_label:>4}"
        lines.append(row)

    badge = ""
    if is_fallback and sync_time:
        badge = f"\n⚠️ <i>Офлайн-снимок: {sync_time}</i>"
    elif sync_time:
        badge = f"\n🕒 <i>Обновлено: {sync_time}</i>"

    table_content = "\n".join(lines)
    return (
        f"{title}{badge}\n\n"
        f"<pre>{table_content}</pre>\n\n"
        f"📄 <b>Страница {page} из {total_pages}</b>\n"
        f"{footer}"
    )


def format_player_rating_card(dto: PlayerRatingDTO) -> str:
    """Format player rating card into monospace block strictly <= 28-30 characters per line.

    Layout in <pre> block:
        ⭐ OVR: 98 [СУПЕРЗВЕЗДА]
        Сезон: 1995-96 │ 🏀 СОВРЕМ.
        ────────────────────────────
        SCO 99 [██████████]
        PLM 88 [████████░░]
        DEF 96 [█████████░]
        REB 82 [████████░░]
        IMP 99 [██████████]
        ────────────────────────────
        Позиция: G │ База: 82 матча

    Args:
        dto: PlayerRatingDTO containing evaluated overall rating, sub-metrics, and metadata.

    Returns:
        Monospace formatted string wrapped in <pre>...</pre>.
    """
    divider = "─" * 28

    gp = dto.games_played
    # Russian grammatical agreement for games
    if 11 <= (gp % 100) <= 19:
        gp_suffix = "матчей"
    elif (gp % 10) == 1:
        gp_suffix = "матч"
    elif 2 <= (gp % 10) <= 4:
        gp_suffix = "матча"
    else:
        gp_suffix = "матчей"

    line1 = f"⭐ OVR: {dto.overall} [{dto.tier_label}]"
    line2 = f"Сезон: {dto.season} │ {dto.era_badge}"
    line_pos = f"Позиция: {dto.position} │ База: {gp} {gp_suffix}"

    pre_lines = [
        line1,
        line2,
        divider,
        f"SCO {dto.metrics.scoring:2d} {render_bar(dto.metrics.scoring, length=10)}",
        f"PLM {dto.metrics.playmaking:2d} {render_bar(dto.metrics.playmaking, length=10)}",
        f"DEF {dto.metrics.defense:2d} {render_bar(dto.metrics.defense, length=10)}",
        f"REB {dto.metrics.rebounding:2d} {render_bar(dto.metrics.rebounding, length=10)}",
        f"IMP {dto.metrics.impact:2d} {render_bar(dto.metrics.impact, length=10)}",
        divider,
        line_pos,
    ]

    pre_content = "\n".join(pre_lines)
    return f"👤 <b>{dto.player_name}</b>\n\n<pre>\n{pre_content}\n</pre>"


RATING_METRICS_TOOLTIPS = (
    "📖 <b>Компоненты рейтинга:</b>\n"
    "• <b>SCO (Скоринг):</b> Набор очков (PTS) и эффективность бросков (TS% / FG%)\n"
    "• <b>PLM (Плеймейкинг):</b> Передачи (AST), чистота контроля мяча (AST/TOV)\n"
    "• <b>DEF (Защита):</b> Перехваты и блоки (Stocks), персональные фолы (PF)\n"
    "• <b>REB (Подборы):</b> Работа на щитах в атаке (OREB) и защите (DREB)\n"
    "• <b>IMP (Импакт):</b> Продуктивность матча Hollinger GmSc и влияние на результат"
)


def format_ai_analytics_screen(
    payload: AIAnalyticsPayloadDTO,
    player_name: Optional[str] = None,
) -> str:
    """Format AI Lab screen with deterministic percentile rating and tactical scouting report.

    Layout:
        🧠 <b>AI LAB: АНАЛИТИЧЕСКИЙ ПРОФИЛЬ</b>
        Игрок: <b>{player_name}</b> (Сезон {season})

        <pre>
        ⭐ OVR: 98 [{tier_label}]
        Эра: {era_badge} │ Поз: {position}
        ────────────────────────────
        SCO 99 [██████████]
        PLM 88 [████████░░]
        DEF 96 [█████████░]
        REB 82 [████████░░]
        IMP 99 [██████████]
        ────────────────────────────
        Матчей в базе: {games_played}
        </pre>

        📖 <b>Компоненты рейтинга:</b>
        • <b>SCO (Скоринг):</b> Набор очков (PTS) и эффективность бросков (TS% / FG%)
        • <b>PLM (Плеймейкинг):</b> Передачи (AST), чистота контроля мяча (AST/TOV)
        • <b>DEF (Защита):</b> Перехваты и блоки (Stocks), персональные фолы (PF)
        • <b>REB (Подборы):</b> Работа на щитах в атаке (OREB) и защите (DREB)
        • <b>IMP (Импакт):</b> Продуктивность матча Hollinger GmSc и влияние на результат

        🤖 <b>AI Scouting Report:</b>
        <i>{ai_tactical_summary}</i>

    Strictly satisfies monospace requirement: lines within <pre>...</pre> <= 28-30 chars.

    Args:
        payload: AIAnalyticsPayloadDTO instance with rating and tactical summary.
        player_name: Optional player name if not populated in rating DTO.

    Returns:
        Formatted HTML screen text for Telegram message.
    """
    pname = player_name or (payload.rating.player_name if payload.rating else "Игрок")
    divider = "─" * 28

    if payload.rating:
        r = payload.rating
        pre_lines = [
            f"⭐ OVR: {r.overall} [{r.tier_label}]",
            f"Эра: {r.era_badge} │ Поз: {r.position}",
            divider,
            f"SCO {r.metrics.scoring:2d} {render_bar(r.metrics.scoring, length=10)}",
            f"PLM {r.metrics.playmaking:2d} {render_bar(r.metrics.playmaking, length=10)}",
            f"DEF {r.metrics.defense:2d} {render_bar(r.metrics.defense, length=10)}",
            f"REB {r.metrics.rebounding:2d} {render_bar(r.metrics.rebounding, length=10)}",
            f"IMP {r.metrics.impact:2d} {render_bar(r.metrics.impact, length=10)}",
            divider,
            f"Матчей в базе: {r.games_played}",
        ]
        pre_block = "<pre>\n" + "\n".join(pre_lines) + "\n</pre>"
    else:
        pre_block = ""

    parts = [
        "🧠 <b>AI LAB: АНАЛИТИЧЕСКИЙ ПРОФИЛЬ</b>",
        f"Игрок: <b>{pname}</b> (Сезон {payload.season})",
    ]
    if pre_block:
        parts.extend(["", pre_block, "", RATING_METRICS_TOOLTIPS])
    parts.extend([
        "",
        "🤖 <b>AI Scouting Report:</b>",
        f"<i>{payload.ai_tactical_summary}</i>",
    ])
    return "\n".join(parts).strip()



