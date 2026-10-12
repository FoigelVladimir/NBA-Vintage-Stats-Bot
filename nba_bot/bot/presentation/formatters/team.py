"""Team formatting; compatibility exports live in grid_formatter."""

import math
from typing import Literal, Optional

from bot.presentation.formatters.engine import pad_cell
from bot.schemas.team import TeamAdvancedStatsDTO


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
        from bot.schemas.operations import current_season

        period = season or current_season()
        if period < current_season():
            from bot.analytics.metric_availability import historical_ratings_absence

            title = (
                "РЕЙТИНГ ЗАЩИТЫ (DRTG)" if metric == "drtg" else "РЕЙТИНГ АТАКИ (ORTG)"
            )
            return (
                f"📊 <b>{title} · {period}</b>\n\n{historical_ratings_absence(period)}"
            )
        return f"📊 <b>Рейтинги команд ({period})</b>\nПодтвержденные рейтинги текущего сезона пока отсутствуют."

    season_badge = f" • {season}" if season else ""
    if metric == "drtg":
        # Sort ascending (lower is better for defense: #1 with lowest DRTG)
        sorted_teams = sorted(
            teams,
            key=lambda t: t.drtg if t.drtg is not None else 999.0,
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
        val = team.drtg if metric == "drtg" else team.ortg
        shown = f"{val:.1f}" if val is not None else "—"

        # Absolute rank strictly dynamic by sorted position and pagination:
        # 1st row -> #1, 2nd row -> #2 ... 9th row -> #9, 10th row -> #10
        complete_metric = all(getattr(t, metric) is not None for t in teams)
        rank_label = f"#{idx}" if complete_metric else "—"
        row = f"{idx:>2}   {abbr:<3}    {shown:>5}    {rank_label:>4}"
        lines.append(row)

    badge = ""
    if is_fallback and sync_time:
        badge = f"\n<i>Данные на {sync_time}</i>"
    elif sync_time:
        badge = f"\n<i>Данные на {sync_time}</i>"

    table_content = "\n".join(lines)
    if any(getattr(t, metric) is None for t in teams):
        footer += "\n— означает отсутствие показателя; место в лиге при неполном покрытии не определяется."
    return (
        f"{title}{badge}\n\n"
        f"<pre>{table_content}</pre>\n\n"
        f"📄 <b>Страница {page} из {total_pages}</b>\n"
        f"{footer}"
    )
