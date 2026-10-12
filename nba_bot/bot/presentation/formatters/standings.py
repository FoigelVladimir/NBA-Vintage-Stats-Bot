"""Standings formatting; compatibility exports live in grid_formatter."""

import math
from typing import Any, Sequence

from bot.schemas.team import TeamStandingEntryDTO


def format_standings_table(rows: list[dict[str, Any]]) -> str:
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
    official_order = bool(rows) and all(r.get("rank") is not None for r in rows)
    position_header = "#" if official_order else "№"
    headers = (
        f"{position_header:>2} {'KOM':<3} {'W-L':>5} {'WIN%':>5} {'GB':>4} {'STRK':>4}"
    )
    divider = "─" * 28
    assert len(headers) == 28, f"Header length mismatch: {len(headers)} != 28"
    assert len(divider) == 28, f"Divider length mismatch: {len(divider)} != 28"

    lines = [headers, divider]
    for index, r in enumerate(rows, 1):
        display_position = r["rank"] if official_order else index
        rank_str = f"{str(display_position)[:2]:>2}"
        team_str = f"{str(r['team'])[:3]:<3}"
        wl_str = f"{str(r['w_l'])[:5]:>5}"

        raw_pct = r.get("win_pct")
        if raw_pct is None or (
            isinstance(raw_pct, (int, float))
            and (math.isnan(raw_pct) or math.isinf(raw_pct))
        ):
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

        if (
            is_leader
            or raw_gb in (0, 0.0, "0", "0.0", "-", None)
            or str(raw_gb).strip() in ("", "-", "0", "0.0")
        ):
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
            "w_l": f"{t.wins}-{t.losses}"
            if t.wins is not None and t.losses is not None
            else "—",
            "win_pct": t.win_pct,
            "gb": str(t.games_back),
            "strk": t.streak,
        }
        for t in teams
    ]
    return format_standings_table(rows)
