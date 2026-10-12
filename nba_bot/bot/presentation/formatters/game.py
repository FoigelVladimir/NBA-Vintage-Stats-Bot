"""Game formatting; compatibility exports live in grid_formatter."""

import math
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from bot.domain.game_time import moscow_start
from bot.presentation.formatters.engine import pad_cell


def format_scoreboard_view(scoreboard: Any, date_label: Optional[str] = None) -> str:
    """Format daily scoreboard into monospace view strictly adhering to <= 30 chars per line."""
    date_str = getattr(scoreboard, "date_str", "")
    games = getattr(scoreboard, "games", [])

    has_overnight = False
    for g in games:
        t_msk = getattr(g, "start_time_msk", None)
        if t_msk:
            time_match = re.match(r"(\d{1,2}):", str(t_msk))
            if time_match and int(time_match.group(1)) < 12:
                has_overnight = True
                break
        elif (
            getattr(g, "start_time_utc", None)
            and g.start_time_utc.utcoffset() is not None
        ):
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
        lines = [header_line, divider]
    elif (
        has_overnight
        and date_str
        and len(date_str) == 10
        and date_str[4] == "-"
        and date_str[7] == "-"
    ):
        y, m, d = date_str.split("-")
        try:
            dt_et = datetime(int(y), int(m), int(d))
            dt_next = dt_et + timedelta(days=1)
            d_et = f"{d}.{m}"
            d_next = dt_next.strftime("%d.%m")
            title_line = "📅 МАТЧИ ДНЯ"
            header_box = f"│ 📅 {d_et} (НОЧЬ НА {d_next})  │"
            lines = [title_line, header_box, divider]
        except Exception:
            lines = [f"📅 МАТЧИ {d}.{m} (МСК)", divider]
    elif date_str and len(date_str) == 10 and date_str[4] == "-" and date_str[7] == "-":
        y, m, d = date_str.split("-")
        display_date = f"{d}.{m}"
        header_line = f"📅 МАТЧИ {display_date} (МСК)"
        if len(header_line) > 28:
            header_line = header_line[:28]
        lines = [header_line, divider]
    else:
        display_date = date_str or "СЕГОДНЯ"
        header_line = f"📅 МАТЧИ {display_date} (МСК)"
        if len(header_line) > 28:
            header_line = header_line[:28]
        lines = [header_line, divider]

    if not games:
        lines.append("В этот день матчей нет.")
        return "\n".join(lines)

    for game in games:
        status = getattr(game, "status", None)
        game_clock = getattr(game, "game_clock", None)
        status_val = (
            status.value
            if status is not None and hasattr(status, "value")
            else str(status or "").lower()
        )

        if status_val == "live":
            clock_text = f" │ {game_clock}" if game_clock else ""
            status_line = f"🟢 LIVE{clock_text}"
        elif status_val == "final":
            ot_text = (
                f" ({game_clock})"
                if game_clock and "ot" in str(game_clock).lower()
                else ""
            )
            status_line = f"🏁 FINAL{ot_text}"
        else:
            time_str = moscow_start(
                getattr(game, "start_time_utc", None),
                getattr(game, "start_time_msk", None),
            )
            status_line = f"⏳ {time_str}"

        if len(status_line) > 28:
            status_line = status_line[:28]
        lines.append(status_line)

        away_tid = getattr(game, "away_team_id", 0)
        home_tid = getattr(game, "home_team_id", 0)

        away_tri = getattr(game, "away_team_tri", None)
        if not away_tri or away_tri == "AWY":
            from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
            from bot.schemas.team_ids import TEAM_ID_TO_ABBR

            away_tri = (
                TEAM_ID_TO_ABBR.get(away_tid)
                or FranchiseLineageRegistry.get_team_identity(away_tid).abbreviation
                or "NBA"
            )

        home_tri = getattr(game, "home_team_tri", None)
        if not home_tri or home_tri == "HOM":
            from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
            from bot.schemas.team_ids import TEAM_ID_TO_ABBR

            home_tri = (
                TEAM_ID_TO_ABBR.get(home_tid)
                or FranchiseLineageRegistry.get_team_identity(home_tid).abbreviation
                or "NBA"
            )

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
    msk_time = last_updated.astimezone(timezone(timedelta(hours=3))).strftime(
        "%H:%M:%S"
    )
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
    total_h_pts = sum(p for p in home_periods if isinstance(p, int)) + sum(
        p for p in home_ot if isinstance(p, int)
    )
    total_a_pts = sum(p for p in away_periods if isinstance(p, int)) + sum(
        p for p in away_ot if isinstance(p, int)
    )
    all_empty = not home_periods and not away_periods

    is_scheduled = status == "scheduled" or getattr(status, "value", "") == "scheduled"
    if all_empty or (
        is_scheduled
        and (home_score or 0) == 0
        and (away_score or 0) == 0
        and total_h_pts == 0
        and total_a_pts == 0
    ):
        return ""

    has_ot = bool(home_ot or away_ot)

    # Determine current period/quarter for LIVE formatting
    clock_str = str(getattr(game, "game_clock", "") or "").lower()
    is_live = status == "live" or getattr(status, "value", "") == "live"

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
        from bot.schemas.team_ids import TEAM_ID_TO_ABBR

        away_tri = (
            TEAM_ID_TO_ABBR.get(away_tid)
            or FranchiseLineageRegistry.get_team_identity(away_tid).abbreviation
            or "NBA"
        )

    home_tri = getattr(game, "home_team_tri", None)
    if not home_tri or home_tri == "HOM":
        from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
        from bot.schemas.team_ids import TEAM_ID_TO_ABBR

        home_tri = (
            TEAM_ID_TO_ABBR.get(home_tid)
            or FranchiseLineageRegistry.get_team_identity(home_tid).abbreviation
            or "NBA"
        )

    away_tri = str(away_tri)[:3].upper()
    home_tri = str(home_tri)[:3].upper()

    if has_ot:
        a_ot_val = sum(away_ot) if away_ot else 0
        h_ot_val = sum(home_ot) if home_ot else 0
        a_ot_str = str(a_ot_val).rjust(2)
        h_ot_str = str(h_ot_val).rjust(2)

        header = "КОМ   1   2   3   4  OT  TOT"
        sep = "────────────────────────────"
        away_r = f"{away_tri}  {a_q[0]}  {a_q[1]}  {a_q[2]}  {a_q[3]}  {a_ot_str}  {a_tot_str}"
        home_r = f"{home_tri}  {h_q[0]}  {h_q[1]}  {h_q[2]}  {h_q[3]}  {h_ot_str}  {h_tot_str}"
    else:
        header = "КОМ   1   2   3   4  TOT"
        sep = "────────────────────────"
        away_r = f"{away_tri}  {a_q[0]}  {a_q[1]}  {a_q[2]}  {a_q[3]}  {a_tot_str}"
        home_r = f"{home_tri}  {h_q[0]}  {h_q[1]}  {h_q[2]}  {h_q[3]}  {h_tot_str}"

    lines = [header, sep, away_r, home_r]
    for idx, line in enumerate(lines):
        if len(line) > 29:
            lines[idx] = line[:29]

    return f"<pre>{chr(10).join(lines)}</pre>"


def format_box_score_page(
    team_box: Any, page: int = 1, per_page: int = 5, width: int = 28
) -> str:
    """Format team box score page into strict monospace grid adhering to <= 30 chars per line."""
    tid = getattr(team_box, "team_id", 0)
    team_tri = getattr(team_box, "team_tri", None)
    if not team_tri or team_tri in ("HOM", "AWY"):
        from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
        from bot.schemas.team_ids import TEAM_ID_TO_ABBR

        team_tri = (
            TEAM_ID_TO_ABBR.get(tid)
            or FranchiseLineageRegistry.get_team_identity(tid).abbreviation
            or "NBA"
        )
    team_tri = str(team_tri)[:3].upper()

    team_name = getattr(team_box, "team_name", None)
    if not team_name or team_name in ("Home Team", "Away Team", "Team"):
        from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry

        team_name = (
            FranchiseLineageRegistry.get_team_identity(tid).team_name or team_tri
        )
    total_score = getattr(team_box, "total_score", 0)
    all_players = getattr(team_box, "all_players", []) or []

    total_players = len(all_players)
    total_pages = (
        max(1, math.ceil(total_players / per_page)) if total_players > 0 else 1
    )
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
        table_hdr = "│ ИГРОК    MIN PTS REB AST │"
        mid_border = "├" + "─" * 26 + "┤"
        bot_border = "└" + "─" * 26 + "┘"
    else:
        top_border = "┌" + "─" * 28 + "┐"
        table_hdr = "│ ИГРОК     MIN PTS REB AST  │"
        mid_border = "├" + "─" * 28 + "┤"
        bot_border = "└" + "─" * 28 + "┘"

    table_lines = [title_line, meta_line, top_border, table_hdr, mid_border]

    if not page_players:
        empty_inner = pad_cell("Состав пуст", len(top_border) - 4, align="center")
        empty_row = f"│ {empty_inner} │"
        if len(empty_row) > len(top_border):
            empty_row = empty_row[: len(top_border)]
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
