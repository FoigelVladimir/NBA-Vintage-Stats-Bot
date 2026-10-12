"""Engine formatting; compatibility exports live in grid_formatter."""

import math
import re
from typing import Any, Optional, Sequence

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
            raise ValueError(
                f"Rendered row '{row_str}' length ({len(row_str)}) exceeds {MAX_GRID_WIDTH} limit!"
            )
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
    if (
        len(parts) > 1
        and len(parts[0].strip()) == 1
        and not parts[0].strip().startswith("-")
    ):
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


def format_traded_team_label(
    team_abbr: str, traded_teams: Optional[list[str]] = None
) -> str:
    """Format team label, displaying traded teams sequence for multi-team seasons."""
    if str(team_abbr).upper() == "TOT" and traded_teams:
        joined = "/".join(traded_teams)
        label = f"TOT ({joined})"
        if len(label) > 28:
            return f"TOT ({'/'.join(t[:3] for t in traded_teams)})"[:28]
        return label
    return team_abbr


def format_game_log_header(
    game_date: str, matchup: str, wl: Optional[str] = None
) -> str:
    """Preserve complete opponent names; Telegram wraps long plain text lines."""

    def _clean_date(raw_date: str) -> str:
        if not raw_date:
            return "--.--"
        if len(raw_date) >= 10 and raw_date[4] == "-" and raw_date[7] == "-":
            parts = raw_date.split("-")
            return f"{parts[2][:2]}.{parts[1]}"
        months = {
            "JAN": "01",
            "FEB": "02",
            "MAR": "03",
            "APR": "04",
            "MAY": "05",
            "JUN": "06",
            "JUL": "07",
            "AUG": "08",
            "SEP": "09",
            "OCT": "10",
            "NOV": "11",
            "DEC": "12",
        }
        tokens = raw_date.replace(",", "").split()
        if len(tokens) >= 2 and tokens[0].upper() in months:
            month = months[tokens[0].upper()]
            day = tokens[1].zfill(2)
            return f"{day}.{month}"
        return raw_date[:5]

    dt = _clean_date(game_date)
    import re

    matchup_clean = re.sub(r"\s+(?:vs\.?|@)\s+", " VS ", matchup, flags=re.IGNORECASE)

    wl_str = f" ({wl})" if wl else ""
    header = f"{dt} {matchup_clean}{wl_str}"
    return header
