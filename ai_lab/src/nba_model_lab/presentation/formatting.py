"""Experimental visual formatting for player rating cards and AI insight screens."""
from typing import Optional

from nba_model_lab.contracts import AIAnalyticsPayloadDTO, PlayerRatingDTO


def render_bar(
    pct: float,
    length: int = 10,
    fill_char: str = "█",
    empty_char: str = "░",
    max_val: Optional[float] = None,
) -> str:
    """Render graphical progress bar for percentage or gauge values."""
    if max_val is not None and max_val > 0:
        val = pct / max_val
    else:
        val = pct if pct <= 1.0 else (pct / 100.0)

    clamped = max(0.0, min(1.0, val))
    filled_count = int(round(clamped * length))
    empty_count = max(0, length - filled_count)
    return f"[{fill_char * filled_count}{empty_char * empty_count}]"


def format_player_rating_card(dto: PlayerRatingDTO) -> str:
    """Format player rating card into monospace block strictly <= 28-30 characters per line."""
    divider = "─" * 28

    gp = dto.games_played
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
    """Format AI Lab screen with deterministic percentile rating and tactical scouting report."""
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
