"""Handlers and visual formatting for interactive player cards and statistics branches."""
import logging
from html import escape
from typing import Any, Optional

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, LinkPreviewOptions
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.season_roster import SeasonRosterRepository
from bot.presentation.media_preview import (
    build_player_headshot_url,
    build_zero_payload_preview,
)
from bot.keyboards import (
    PlayerNavCallback,
    get_advanced_stats_kb,
    get_ai_seasons_paginator_kb,
    get_back_to_card_kb,
    get_gamelog_kb,
    get_player_ai_insight_kb,
    get_player_card_kb,
    get_player_rating_kb,
    get_seasons_paginator_kb,
)
from bot.presentation.grid_formatter import (
    RATING_METRICS_TOOLTIPS,
    format_ai_analytics_screen,
    format_game_log_header,
    format_pct_val,
    format_player_rating_card,
    format_plus_minus,
    format_traded_team_label,
    render_bar,
)
from bot.schemas.ml_features import AIAnalyticsPayloadDTO
from bot.schemas.stats import (
    GameLogEntryDTO,
    PlayerAdvancedStatsDTO,
    PlayerBioDTO,
    PlayerCareerStatsDTO,
    PlayerSeasonStatsDTO,
    PlayerSeasonSummaryDTO,
)
from bot.services.base_stats_provider import BaseStatsProvider, StatsServiceUnavailableError
import asyncio
from bot.services.local_stats_provider import LocalStatsProvider

from bot.handlers.screen_request import screen_request, is_current, show_error, edit as edit_screen

logger = logging.getLogger(__name__)

router = Router(name="player_router")
stats_provider: BaseStatsProvider = LocalStatsProvider()


def set_stats_provider(provider: BaseStatsProvider) -> None:
    """Allow injecting a mock or custom stats provider (useful for tests)."""
    global stats_provider
    stats_provider = provider


METRICS_TOOLTIPS_BLOCK = (
    "💡 <b>Краткая справка:</b>\n"
    "• <b>USG%</b> — доля завершенных атак команды (20% среднее, 30%+ лидер)\n"
    "• <b>TS%</b> — истинный процент попаданий с учетом 3-очковых и штрафных (норма ~57%)\n"
    "• <b>eFG%</b> — эффективность бросков с дуги (бонус +50% за трехочковый)\n"
    "• <b>GmSc</b> — продуктивность матча (10 старт, 20+ All-Star, 30+ суперзвезда)\n"
    "• <b>AST/TOV</b> — передач на потерю (от 2.5 — элитный контроль)\n"
    "• <b>+/-</b> — баланс очков команды при нахождении игрока на паркете"
)


def format_bio_summary(
    bio: PlayerBioDTO,
    season_stats: Optional[PlayerSeasonStatsDTO] = None,
    career_stats: Optional[PlayerCareerStatsDTO] = None,
    adv_stats: Optional[PlayerAdvancedStatsDTO] = None,
) -> str:
    """Format the primary overview card with integrated efficiency and impact metrics."""
    from bot.analytics.feature_extractor import FeatureExtractor

    status_emoji = "🟡" if bio.is_active is None else "🟢" if bio.is_active else "⚪"
    status_text = "Статус неизвестен" if bio.is_active is None else ("Активен в NBA" if bio.is_active else "Завершил карьеру")

    status_text = {'active':'Действующий игрок NBA', 'free_agent':'Свободный агент', 'retired':'Завершил карьеру', 'historical':'Исторический игрок NBA', 'never_played_nba':'Не играл в NBA', 'unknown':'Статус неизвестен'}.get(bio.nba_status, status_text)
    team_disp = bio.team_name or "Free Agent"
    if season_stats and season_stats.is_traded:
        team_disp = format_traded_team_label(season_stats.team_abbreviation, season_stats.traded_teams)

    has_valid_jersey = (
        bio.jersey_number is not None
        and str(bio.jersey_number).strip() not in ("", "N/A", "#N/A", "None")
        and not str(bio.jersey_number).strip().endswith("N/A")
    )
    clean_jersey = str(bio.jersey_number).strip().lstrip("#") if has_valid_jersey else ""
    jersey_disp = f"  |  #{clean_jersey}" if has_valid_jersey else ""

    lines = [
        f"👤 <b>{bio.name}</b>{jersey_disp}",
        f"🏀 <b>Команда:</b> {team_disp}  |  {bio.position}",
        f"📏 <b>Рост:</b> {bio.height}  |  <b>Вес:</b> {bio.weight}",
        f"🎓 <b>Драфт:</b> {bio.draft}",
        f"{status_emoji} <b>Статус:</b> {status_text}",
        "",
    ]

    if bio.nba_status and bio.nba_status != 'unknown' and bio.status_effective_at:
        lines.insert(-1, f"<i>Статус NBA: источник на {escape(bio.status_effective_at[:10])}</i>")

    if bio.is_active and season_stats and season_stats.gp > 0:
        season_header = f"📊 <b>Текущий сезон ({season_stats.season}):</b>"
        if season_stats.is_traded and season_stats.traded_teams:
            traded_str = "/".join(season_stats.traded_teams)
            season_header = f"📊 <b>Текущий сезон ({season_stats.season} - {traded_str}):</b>"

        min_val = f"{season_stats.min_per_game:.1f}" if season_stats.min_per_game is not None else "—"
        reb_val = f"{season_stats.reb_per_game:.1f}" if season_stats.reb_per_game is not None else "—"
        stl_val = f"{season_stats.stl_per_game:.1f}" if season_stats.stl_per_game is not None else "—"
        blk_val = f"{season_stats.blk_per_game:.1f}" if season_stats.blk_per_game is not None else "—"

        fg_attempts = None
        fg3_attempts = int(round(season_stats.fg3a_per_game * season_stats.gp)) if (season_stats.fg3a_per_game is not None and season_stats.gp) else None
        ft_attempts = None

        fg_str = format_pct_val(season_stats.fg_pct, attempts=fg_attempts, allow_zero_without_attempts=False).strip()
        fg3_str = format_pct_val(season_stats.fg3_pct, attempts=fg3_attempts, allow_zero_without_attempts=False).strip()
        ft_str = format_pct_val(season_stats.ft_pct, attempts=ft_attempts, allow_zero_without_attempts=False).strip()

        lines.extend([
            season_header,
            f"• Игры (GP): <b>{season_stats.gp}</b>  |  Минуты (MIN): <b>{min_val}</b>",
            f"• Очки (PTS): <b>{season_stats.pts_per_game:.1f}</b>  |  Подборы: <b>{reb_val}</b>  |  Передачи: <b>{season_stats.ast_per_game:.1f}</b>",
            f"• Перехваты (STL): <b>{stl_val}</b>  |  Блоки: <b>{blk_val}</b>",
            f"• Броски: FG <b>{fg_str}</b>  |  3PT <b>{fg3_str}</b>  |  FT <b>{ft_str}</b>",
        ])

        # Sprint 6.6 Consolidated Advanced Stats Block:
        # ⏱ XX.X MIN │ +/- +X.X │ USG% XX.X%
        # 🎯 TS% XX.X% │ eFG% XX.X% │ GmSc XX.X │ AST/TOV X.X
        metrics = FeatureExtractor.extract_available_metrics(season_stats, adv_stats)
        pm_str = format_plus_minus(metrics.plus_minus_per_game)
        ts_str = format_pct_val(metrics.true_shooting_pct)
        efg_str = format_pct_val(metrics.effective_fg_pct)
        gmsc_str = f"{metrics.game_score:.1f}" if metrics.game_score is not None else "—"
        ast_tov_str = f"{metrics.ast_to_tov_ratio:.1f}" if metrics.ast_to_tov_ratio is not None else "—"
        usg_val = metrics.usage_pct
        usg_str = format_pct_val(usg_val)

        lines.extend([
            "",
            f"⏱ <b>{min_val} MIN</b> │ +/- <b>{pm_str}</b> │ USG% <b>{usg_str}</b>",
            f"🎯 TS% <b>{ts_str}</b> │ eFG% <b>{efg_str}</b> │ GmSc <b>{gmsc_str}</b> │ AST/TOV <b>{ast_tov_str}</b>",
            "",
            METRICS_TOOLTIPS_BLOCK,
        ])

    elif career_stats and career_stats.gp_total > 0:
        c_fg = format_pct_val(career_stats.fg_pct, allow_zero_without_attempts=False).strip()
        c_fg3 = format_pct_val(career_stats.fg3_pct, allow_zero_without_attempts=False).strip()
        c_ft = format_pct_val(career_stats.ft_pct, allow_zero_without_attempts=False).strip()
        lines.extend([
            f"🏆 <b>Итоги карьеры в NBA ({career_stats.gp_total} матчей):</b>",
            f"• Очки (PTS): <b>{career_stats.pts_per_game:.1f}</b> в среднем (всего: {int(career_stats.pts_total):,})",
            f"• Подборы (REB): <b>{career_stats.reb_per_game:.1f}</b>  |  Передачи (AST): <b>{career_stats.ast_per_game:.1f}</b>",
            f"• Броски: FG <b>{c_fg}</b>  |  3PT <b>{c_fg3}</b>  |  FT <b>{c_ft}</b>",
        ])
    else:
        lines.append("<i>Подробная статистика загружается через меню ниже.</i>")

    # Career Accolades & Rings Showcase (Sprint 7.2)
    try:
        from bot.services.official_analytics_service import OfficialAnalyticsService
        p_id = getattr(bio, "player_id", getattr(bio, "id", None))
        if p_id:
            accolades = OfficialAnalyticsService.get_player_career_accolades(p_id)
            accolades_lines = format_player_accolades_block(accolades)
            if accolades_lines:
                lines.extend(["", *accolades_lines])
    except Exception as exc:
        logger.debug("Failed to calculate accolades for player: %s", exc)

    if season_stats and season_stats.observed_games_only:
        lines.append(f"⚠️ Учтены только сохранённые матчи: {season_stats.gp}. Покрытие сезона неполное.")
    return "\n".join(lines)


def format_player_accolades_block(accolades: Any) -> list[str]:
    """Format career accolades and rings showcase block for player card."""
    has_any = (
        bool(getattr(accolades, "championships", None))
        or (getattr(accolades, "mvp_count", None) or 0) > 0
        or (getattr(accolades, "finals_mvp_count", None) or 0) > 0
        or (getattr(accolades, "dpoy_count", None) or 0) > 0
        or bool(getattr(accolades, "roty_year", None))
        or (getattr(accolades, "sixth_man_count", None) or 0) > 0
        or bool(getattr(accolades, "mip_year", None))
        or (getattr(accolades, "clutch_poy_count", None) or 0) > 0
        or (getattr(accolades, "all_nba_1st", None) or 0) > 0
        or (getattr(accolades, "all_nba_2nd", None) or 0) > 0
        or (getattr(accolades, "all_nba_3rd", None) or 0) > 0
        or (getattr(accolades, "all_def_1st", None) or 0) > 0
        or (getattr(accolades, "all_def_2nd", None) or 0) > 0
        or getattr(accolades, "all_rookie_1st", False)
        or (getattr(accolades, "all_star_appearances", None) or 0) > 0
        or (getattr(accolades, "all_star_selections", None) or 0) > 0
        or (getattr(accolades, "all_star_mvp_count", None) or 0) > 0
    )
    if not has_any:
        return []

    lines = ["🏆 <b>Подтверждённые карьерные достижения:</b>"]

    # 1. Championships
    champs = getattr(accolades, "championships", [])
    if champs:
        lines.append(f"• {len(champs)}× Чемпион NBA ({', '.join(champs)})")

    # 2. MVPs
    mvp_parts = []
    if (getattr(accolades, "mvp_count", None) or 0) > 0:
        mvp_parts.append(f"{accolades.mvp_count}× MVP лиги")
    if (getattr(accolades, "finals_mvp_count", None) or 0) > 0:
        mvp_parts.append(f"{accolades.finals_mvp_count}× MVP Финала")
    if mvp_parts:
        lines.append(f"• {' │ '.join(mvp_parts)}")

    # 3. Major individual awards
    other_parts = []
    if (getattr(accolades, "dpoy_count", None) or 0) > 0:
        other_parts.append(f"{accolades.dpoy_count}× DPOY")
    if (getattr(accolades, "sixth_man_count", None) or 0) > 0:
        other_parts.append(f"{accolades.sixth_man_count}× Лучший шестой")
    if (getattr(accolades, "clutch_poy_count", None) or 0) > 0:
        other_parts.append(f"{accolades.clutch_poy_count}× Clutch POY")
    if getattr(accolades, "mip_year", None):
        other_parts.append(f"MIP ({accolades.mip_year})")
    if other_parts:
        lines.append(f"• {' │ '.join(other_parts)}")

    # 4. All-NBA teams
    a1 = (getattr(accolades, "all_nba_1st", None) or 0)
    a2 = (getattr(accolades, "all_nba_2nd", None) or 0)
    a3 = (getattr(accolades, "all_nba_3rd", None) or 0)
    tot_nba = a1 + a2 + a3
    if tot_nba > 0:
        nba_det = []
        if a1 > 0:
            nba_det.append(f"{a1}× 1st")
        if a2 > 0:
            nba_det.append(f"{a2}× 2nd")
        if a3 > 0:
            nba_det.append(f"{a3}× 3rd")
        lines.append(f"• {tot_nba}× All-NBA ({', '.join(nba_det)})")

    # 5. All-Defensive teams
    d1 = (getattr(accolades, "all_def_1st", None) or 0)
    d2 = (getattr(accolades, "all_def_2nd", None) or 0)
    tot_def = d1 + d2
    if tot_def > 0:
        def_det = []
        if d1 > 0:
            def_det.append(f"{d1}× 1st")
        if d2 > 0:
            def_det.append(f"{d2}× 2nd")
        lines.append(f"• {tot_def}× All-Defensive ({', '.join(def_det)})")

    # 6. All-Star & Rookie
    star_parts = []
    as_apps = (getattr(accolades, "all_star_appearances", None) or 0)
    as_mvps = (getattr(accolades, "all_star_mvp_count", None) or 0)
    if as_apps > 0:
        mvp_tag = f" ({as_mvps}× MVP)" if as_mvps > 0 else ""
        star_parts.append(f"{as_apps}× All-Star{mvp_tag}")
    elif (getattr(accolades,'all_star_selections',None) or 0)>0:
        star_parts.append(f"{accolades.all_star_selections}× выбор в All-Star")
    if as_mvps > 0 and as_apps == 0:
        star_parts.append(f"{as_mvps}× MVP All-Star")
    if getattr(accolades, "roty_year", None):
        star_parts.append(f"ROTY ({accolades.roty_year})")
    elif getattr(accolades, "all_rookie_1st", False):
        star_parts.append("All-Rookie 1st")
    if star_parts:
        lines.append(f"• {' │ '.join(star_parts)}")

    return lines


# Public alias for player card formatting
format_player_card_text = format_bio_summary


def format_career_view(bio: PlayerBioDTO, career: Optional[PlayerCareerStatsDTO]) -> str:
    """Format full career statistics summary."""
    if career is None:
        return f"🏆 <b>Карьера в NBA: {bio.name}</b>\n\nНет данных в новой базе."
    number = lambda value: f"{value:.1f}" if value is not None else "Нет данных"
    total = lambda value: f"{int(value):,}" if value is not None else "Нет данных"
    lines = [
        f"🏆 <b>Карьера в NBA: {bio.name}</b>",
        f"Всего матчей (GP): <b>{career.gp_total}</b>",
        f"Всего игрового времени (MIN): <b>{total(career.min_total)} мин.</b>",
        "",
        "📈 <b>Средние показатели за карьеру (Per Game):</b>",
        f"• Очки (PTS): <b>{career.pts_per_game:.1f}</b>",
        f"• Подборы (REB): <b>{career.reb_per_game:.1f}</b>",
        f"• Передачи (AST): <b>{career.ast_per_game:.1f}</b>",
        f"• Перехваты (STL): <b>{number(career.stl_per_game)}</b>",
        f"• Блок-шоты (BLK): <b>{number(career.blk_per_game)}</b>",
        f"• Минуты (MIN): <b>{number(career.min_per_game)}</b>",
        f"• Точность бросков (FG%): <b>{format_pct_val(career.fg_pct, allow_zero_without_attempts=True).strip()}</b>",
        f"• 3-очковые броски (3PT%): <b>{format_pct_val(career.fg3_pct, allow_zero_without_attempts=True).strip()}</b>",
        f"• Штрафные броски (FT%): <b>{format_pct_val(career.ft_pct, allow_zero_without_attempts=True).strip()}</b>",
        "",
        "📊 <b>Суммарные показатели (Career Totals):</b>",
        f"• Очки: <b>{int(career.pts_total):,}</b>",
        f"• Подборы: <b>{int(career.reb_total):,}</b>",
        f"• Передачи: <b>{int(career.ast_total):,}</b>",
        f"• Перехваты: <b>{total(career.stl_total)}</b>",
        f"• Блок-шоты: <b>{total(career.blk_total)}</b>",
    ]
    return "\n".join(lines)


def format_season_detail(bio: PlayerBioDTO, season: Optional[PlayerSeasonStatsDTO]) -> str:
    """Format detailed view for a single historical season."""
    if season is None:
        return f"🗓 <b>Статистика сезона: {bio.name}</b>\n\nНет данных в новой базе."
    team_lbl = format_traded_team_label(season.team_abbreviation, season.traded_teams)
    min_val = f"{season.min_per_game:.1f}" if season.min_per_game is not None else "—"
    reb_val = f"{season.reb_per_game:.1f}" if season.reb_per_game is not None else "—"
    stl_val = f"{season.stl_per_game:.1f}" if season.stl_per_game is not None else "—"
    blk_val = f"{season.blk_per_game:.1f}" if season.blk_per_game is not None else "—"
    tov_val = f"{season.tov_per_game:.1f}" if season.tov_per_game is not None else "—"

    fg3_attempts = int(round(season.fg3a_per_game * season.gp)) if (season.fg3a_per_game is not None and season.gp) else None
    fg_str = format_pct_val(season.fg_pct, allow_zero_without_attempts=False).strip()
    fg3_str = format_pct_val(season.fg3_pct, attempts=fg3_attempts, allow_zero_without_attempts=False).strip()
    ft_str = format_pct_val(season.ft_pct, allow_zero_without_attempts=False).strip()
    pts_val = f"{season.pts_per_game:.1f}" if season.pts_per_game is not None else "—"
    ast_val = f"{season.ast_per_game:.1f}" if season.ast_per_game is not None else "—"
    gp_val = str(season.gp) if season.gp is not None else "—"

    lines = [
        f"🗓 <b>Сезон {season.season}: {bio.name} ({team_lbl})</b>",
        f"Матчей сыграно (GP): <b>{gp_val}</b>",
        "",
        "📈 <b>Средняя статистика за матч:</b>",
        f"• Очки (PTS): <b>{pts_val}</b>",
        f"• Подборы (REB): <b>{reb_val}</b>",
        f"• Передачи (AST): <b>{ast_val}</b>",
        f"• Перехваты (STL): <b>{stl_val}</b>",
        f"• Блок-шоты (BLK): <b>{blk_val}</b>",
        f"• Потери (TOV): <b>{tov_val}</b>",
        f"• Игровые минуты (MIN): <b>{min_val}</b>",
        "",
        "🎯 <b>Процент попаданий:</b>",
        f"• С игры (FG%): <b>{fg_str}</b>",
        f"• 3-очковые (3PT%): <b>{fg3_str}</b>",
        f"• Штрафные (FT%): <b>{ft_str}</b>",
    ]

    if season.is_traded and season.splits:
        lines.append("")
        lines.append("🔄 <b>Выступления по клубам (Trade Splits):</b>")
        for sp in season.splits:
            pm_split = f" | +/- {format_plus_minus(sp.plus_minus)}" if sp.plus_minus is not None else ""
            lines.append(f"• <b>{sp.team_abbreviation}</b>: {sp.games_played} игр | {sp.pts:.1f} PTS • {sp.ast:.1f} AST{pm_split}")

    if season.observed_games_only:
        lines.append(f"⚠️ Учтены только сохранённые матчи: {season.gp}. Покрытие сезона неполное.")
    from bot.analytics.season_context import annotate
    return annotate("\n".join(lines), season)


def format_full_season_detail(bio, season, advanced=None, local_rows=()):
    """Full period-specific report; participation rows only supplement the season archive."""
    from html import escape
    from bot.analytics.metric_availability import missing_metric_text
    from bot.analytics.feature_extractor import FeatureExtractor
    if season is None:
        period = local_rows[0].season if local_rows else (advanced.season if advanced else "")
        basic = format_local_season_appearances(bio.name, period, local_rows) if local_rows else format_season_detail(bio, None)
    else:
        period = season.season
        basic = format_season_detail(bio, season)
    if advanced is not None and advanced.season not in (None, period):
        advanced = None
    lines = [basic]
    if season is not None:
        for code, label in (("oreb_per_game","Подборы в нападении (OREB)"),
                            ("dreb_per_game","Подборы в защите (DREB)"), ("pf_per_game","Фолы (PF)"),
                            ("fgm_per_game","Попадания с игры (FGM)"), ("fga_per_game","Попытки с игры (FGA)"),
                            ("fg3m_per_game","Трехочковые попадания (3PM)"), ("fg3a_per_game","Трехочковые попытки (3PA)"),
                            ("ftm_per_game","Попадания штрафных (FTM)"), ("fta_per_game","Попытки штрафных (FTA)")):
            value = getattr(season,code)
            lines.append(f"• {label}: <b>{value:.1f}</b> за матч" if value is not None else f"• {label}: — ({missing_metric_text(code,period)})")
        for code, label in (("reb_per_game","REB"),("min_per_game","MIN"),("stl_per_game","STL"),
                            ("blk_per_game","BLK"),("tov_per_game","TOV"),("fg3_pct","3PT%")):
            if getattr(season,code) is None:
                lines.append(f"ℹ️ {label}: {missing_metric_text(code,period)}.")
    metrics = FeatureExtractor.extract_available_metrics(season, advanced)
    groups = [
        ("🎯 Эффективность",[("TS%","true_shooting_pct",100),("eFG%","effective_fg_pct",100),
          ("3PAr","three_point_attempt_rate",100),("FTr","free_throw_attempt_rate",100)]),
        ("⚡ Продуктивность и задействование",[("USG%","usage_pct",100),("GmSc","game_score",1),
          ("AST/TOV","ast_to_tov_ratio",1),("Stocks","stocks_per_game",1)]),
        ("🏟 Влияние на паркете",[("± за матч","plus_minus_per_game",1),
          ("On-Court Net Rating","on_court_net_rating",1),("Off-Court Net Rating","off_court_net_rating",1),
          ("On/Off Differential","on_off_differential",1)])]
    for heading, items in groups:
        lines.extend(["",f"<b>{heading}:</b>"])
        if all(getattr(metrics, field) is None for _,field,_ in items):
            lines.append("В архиве нет подтвержденных показателей этого блока для выбранного сезона.")
            continue
        for label,field,multiplier in items:
            value = getattr(metrics,field)
            display = f"{value*multiplier:.1f}{'%' if multiplier==100 else ''}" if value is not None else f"— ({missing_metric_text(field,period)})"
            lines.append(f"• {label}: <b>{display}</b>")
    if advanced and advanced.impact_coverage_note:
        lines.append(escape(advanced.impact_coverage_note))
    if advanced and advanced.archive_metrics:
        lines.extend(["","<b>Дополнительные показатели Advanced-архива:</b>"])
        lines.extend(f"• {escape(code)}: <b>{value:.3f}</b>" for code,value in advanced.archive_metrics.items())
        lines.append("PER — эффективность; WS/OWS/DWS — вклад в победы; BPM/OBPM/DBPM — оценка по бокс-скору; VORP — вклад относительно замены. Это не On/Off.")
    if local_rows and season is not None:
        lines.extend(["", "<b>Участие по клубам:</b>"])
        for row in local_rows:
            points = f"{row.points:,}" if row.points is not None else "—"
            fg = f"{100 * row.fgm / row.fga:.1f}%" if row.fgm is not None and row.fga else "—"
            ft = f"{100 * row.ftm / row.fta:.1f}%" if row.ftm is not None and row.fta else "—"
            lines.append(f"• {escape(row.team_tri)}: {row.games_played} игр · {points} очков · FG {fg} · FT {ft}")
        if any(row.coverage_status == 'partial' for row in local_rows):
            lines.append("Каталог матчей покрыт частично; сезонные итоги выше читаются из отдельного сезонного архива.")
    from bot.analytics.season_context import annotate
    return annotate("\n".join(lines), advanced or season)


def season_report_pages(text, limit=3500):
    pages, current = [], []
    for line in text.splitlines():
        if current and len("\n".join(current + [line])) > limit:
            pages.append("\n".join(current)); current=[]
        current.append(line)
    if current:
        pages.append("\n".join(current))
    return pages or [text]


def format_local_season_appearances(name: str, season_id: str, rows) -> str:
    """Render locally stored team splits without inventing missing statistics."""
    gp = sum(row.games_played for row in rows)
    points_known = all(row.points is not None for row in rows)
    points_total = sum(row.points or 0 for row in rows) if points_known else None
    fgm_known = all(row.fgm is not None and row.fga is not None for row in rows)
    fgm = sum(row.fgm or 0 for row in rows) if fgm_known else None
    fga = sum(row.fga or 0 for row in rows) if fgm_known else None
    ftm_known = all(row.ftm is not None and row.fta is not None for row in rows)
    ftm = sum(row.ftm or 0 for row in rows) if ftm_known else None
    fta = sum(row.fta or 0 for row in rows) if ftm_known else None

    def pct(made, attempted):
        return f"{made / attempted * 100:.1f}%" if made is not None and attempted else "—"

    teams = ", ".join(row.team_tri for row in rows)
    status = "частичное" if any(row.coverage_status == "partial" for row in rows) else "по каталогу матчей полное"
    lines = [
        f"🗓 <b>Сезон {season_id}: {name} ({teams})</b>",
        f"Регулярный сезон · матчей: <b>{gp}</b>",
        f"Очки: <b>{points_total:,}</b> ({points_total / gp:.1f} за матч)" if points_total is not None and gp else "Очки: <b>—</b>",
        f"FG: <b>{fgm if fgm is not None else '—'}/{fga if fga is not None else '—'}</b> · {pct(fgm, fga)}",
        f"FT: <b>{ftm if ftm is not None else '—'}/{fta if fta is not None else '—'}</b> · {pct(ftm, fta)}",
        f"Покрытие каталога матчей: {status}. Неизвестные поля показаны прочерком.",
        "",
        "<b>По командам:</b>",
    ]
    for row in rows:
        row_points = f"{row.points:,}" if row.points is not None else "—"
        row_fg = pct(row.fgm, row.fga)
        row_ft = pct(row.ftm, row.fta)
        lines.append(f"• {row.team_tri}: {row.games_played} игр · {row_points} очков · FG {row_fg} · FT {row_ft}")
    if len({row.team_id for row in rows}) > 1:
        from bot.database.season_player_context import last_game
        observed = last_game(rows[0].player_id, season_id)
        lines.append("↔ Выступал за несколько клубов; конечная команда сезона не подтверждена.")
        if observed:
            lines.append(f"Последний зафиксированный матч: {observed['team_tri']} · {observed['date'][:10]}")
    return "\n".join(lines)


def _format_log_date(raw_date: str) -> str:
    """Format raw game date into compact DD.MM format."""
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


def format_game_log(
    bio: PlayerBioDTO,
    entries: list[GameLogEntryDTO],
    season_type: str = "Regular Season",
) -> str:
    """Format game logs into 2-line hierarchical cards with contextual badges."""
    is_po = "playoff" in season_type.lower()
    is_preseason = season_type == "Pre Season"
    if entries and entries[0].season_id:
        slice_badge = f"🏆 Плей-офф {entries[0].season_id}" if is_po else f"🏀 Регулярка {entries[0].season_id}"
    else:
        slice_badge = "🏆 Матчи Плей-офф" if is_po else "🏀 Регулярный чемпионат"

    if is_preseason:
        slice_badge = "⚡ Предсезонка" + (f" {entries[0].season_id}" if entries and entries[0].season_id else "")

    seasons = list(dict.fromkeys(entry.season_id for entry in entries if entry.season_id))
    if len(seasons) > 1:
        competition_label = "⚡ Предсезонка" if is_preseason else "🏆 Плей-офф" if is_po else "🏀 Регулярка"
        slice_badge = f"{competition_label}; сезоны: {' / '.join(seasons)}"

    if bio.is_active is False:
        header_title = f"📜 <b>ПОСЛЕДНИЕ МАТЧИ В АРХИВЕ: {bio.name}</b>"
    else:
        header_title = f"📅 <b>ПОСЛЕДНИЕ МАТЧИ: {bio.name}</b>"

    lines = [
        header_title,
        f"Срез: <b>{slice_badge}</b>",
        "",
    ]
    if not entries:
        lines.append("<i>Матчи не найдены для выбранного типа турнира.</i>")
        return "\n".join(lines)

    for e in entries:
        header_text = format_game_log_header(e.game_date, e.matchup, e.wl)
        badge = e.game_badge or ("⚡ PRE" if is_preseason else "🏆 ПО" if is_po else "🏀 РЕГ")
        fg_str = f"{int(round(e.fg_pct * 100))}%" if e.fg_pct is not None else "—"

        lines.append(f"• <b>{header_text}</b>")
        if len(seasons) > 1 and e.season_id:
            lines.append(f"  Сезон: {e.season_id}")
        lines.append(f"└ {badge} | {e.pts if e.pts is not None else '—'} PTS • {e.reb if e.reb is not None else '—'} REB • {e.ast if e.ast is not None else '—'} AST │ FG {fg_str}")
        if e.series_status:
            lines.append(f"  └ <i>{e.series_status}</i>")

    return "\n".join(lines)


def format_advanced_stats(
    bio: PlayerBioDTO,
    adv: Optional[PlayerAdvancedStatsDTO],
    season_stats: Optional[PlayerSeasonStatsDTO] = None,
) -> str:
    """Format verified official NBA and Basketball-Reference metrics with On/Off differential."""
    from bot.analytics.feature_extractor import FeatureExtractor

    metrics = FeatureExtractor.extract_available_metrics(season_stats, adv)

    ts_pct_str = format_pct_val(metrics.true_shooting_pct)
    efg_pct_str = format_pct_val(metrics.effective_fg_pct)

    gm_sc = metrics.game_score
    if gm_sc is not None:
        if gm_sc >= 20.0:
            gm_tag = "(Уровень All-NBA)"
        elif gm_sc >= 15.0:
            gm_tag = "(Высокая продуктивность)"
        elif gm_sc >= 10.0:
            gm_tag = "(Игрок старта)"
        else:
            gm_tag = "(Ротация)"
        gm_sc_str = f"{gm_sc:.1f} {gm_tag}"
    else:
        gm_sc_str = "—"

    ast_tov = metrics.ast_to_tov_ratio
    if ast_tov is not None:
        if ast_tov >= 2.5:
            ast_tag = "(Бережность к мячу)"
        elif ast_tov >= 1.8:
            ast_tag = "(Хороший контроль)"
        else:
            ast_tag = "(Рискованный розыгрыш)"
        ast_tov_str = f"{ast_tov:.2f} {ast_tag}"
    else:
        ast_tov_str = "—"

    threepar_str = format_pct_val(metrics.three_point_attempt_rate)
    ftr_str = format_pct_val(metrics.free_throw_attempt_rate)
    stocks_str = f"{metrics.stocks_per_game:.1f}" if metrics.stocks_per_game is not None else "—"

    pm_str = format_plus_minus(metrics.plus_minus_per_game)
    on_court_str = f"{metrics.on_court_net_rating:.1f}" if metrics.on_court_net_rating is not None else "—"
    off_court_str = f"{metrics.off_court_net_rating:.1f}" if metrics.off_court_net_rating is not None else "—"
    on_off_diff_str = format_plus_minus(metrics.on_off_differential)

    season_label = season_stats.season if season_stats is not None else (getattr(adv, "season", None) or "Период неизвестен")
    team_name = bio.team_name or "NBA"
    if season_stats is not None:
        team_name = season_stats.team_abbreviation
    if season_stats and season_stats.is_traded:
        team_name = format_traded_team_label(season_stats.team_abbreviation, season_stats.traded_teams)

    usg_val = metrics.usage_pct
    usg_str = format_pct_val(usg_val)

    lines = [
        f"📈 <b>ОФИЦИАЛЬНАЯ РАСШИРЕННАЯ СТАТИСТИКА: {bio.name}</b>",
        f"Период: {season_label} | {team_name}",
        "— = нет данных для этого периода.",
        "",
        "🎯 <b>Эффективность бросков:</b>",
        f"├ True Shooting (TS%):      <b>{ts_pct_str}</b>",
        f"├ Effective FG (eFG%):      <b>{efg_pct_str}</b>",
        f"├ 3P Attempt Rate (3PAr):   <b>{threepar_str}</b>",
        f"└ FT Attempt Rate (FTr):    <b>{ftr_str}</b>",
        "",
        "⚡️ <b>Продуктивность и розыгрыш:</b>",
        f"├ USG% (Usage Rate):        <b>{usg_str}</b>",
        f"├ Game Score (Hollinger):   <b>{gm_sc_str}</b>",
        f"├ AST/TOV Ratio:            <b>{ast_tov_str}</b>",
        f"└ Stocks (STL + BLK):       <b>{stocks_str}</b> за игру",
        "",
        "🏟 <b>Влияние на паркете (Impact & On/Off):</b>",
        f"├ +/- за матч:              <b>{pm_str}</b>",
        f"├ On-Court Net Rating:      <b>{on_court_str}</b>",
        f"├ Off-Court Net Rating:     <b>{off_court_str}</b>",
        f"└ On/Off Differential:      <b>{on_off_diff_str}</b>",
        "",
        METRICS_TOOLTIPS_BLOCK,
    ]
    blocks = (
        ("🎯 <b>Эффективность бросков:</b>",
         (metrics.true_shooting_pct, metrics.effective_fg_pct,
          metrics.three_point_attempt_rate, metrics.free_throw_attempt_rate)),
        ("⚡️ <b>Продуктивность и розыгрыш:</b>",
         (metrics.usage_pct, metrics.game_score, metrics.ast_to_tov_ratio, metrics.stocks_per_game)),
        ("🏟 <b>Влияние на паркете (Impact & On/Off):</b>",
         (metrics.plus_minus_per_game, metrics.on_court_net_rating,
          metrics.off_court_net_rating, metrics.on_off_differential)),
    )
    for heading, values in blocks:
        if all(value is None for value in values):
            start = lines.index(heading)
            lines[start + 1:start + 5] = ["В архиве нет этих показателей для данного периода."]
    if adv and adv.impact_coverage_note:
        lines.append(adv.impact_coverage_note)
    from bot.analytics.season_context import annotate
    return annotate("\n".join(lines), adv or season_stats)


def format_ai_insight(bio: PlayerBioDTO, payload: Optional[AIAnalyticsPayloadDTO] = None) -> str:
    """Format AI Lab screen with deterministic percentile rating and tactical report."""
    if payload:
        return format_ai_analytics_screen(payload, player_name=bio.name)
    dummy_payload = AIAnalyticsPayloadDTO(
        player_id=bio.player_id,
        season="2024-25" if bio.is_active else "1995-96",
    )
    return format_ai_analytics_screen(dummy_payload, player_name=bio.name)


async def safe_edit_content(
    callback: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup,
    link_preview_options: Optional[LinkPreviewOptions] = None,
) -> None:
    """Seamlessly edit message text or caption without duplicating messages."""
    await edit_screen(callback, text, reply_markup, link_preview_options)


async def send_player_card(
    target_message,
    player_id: int,
    is_edit: bool = False,
    back_to: str = ""
) -> None:
    """Fetch player data and render primary card with zero-payload preview and back_to support."""
    bio = await stats_provider.get_player_bio(player_id)

    season_stats = None
    career_stats = None
    adv_stats = None
    if bio.is_active:
        try:
            season_stats = await stats_provider.get_current_season_stats(player_id)
        except Exception:
            pass
        try:
            adv_stats = await stats_provider.get_advanced_stats(player_id)
        except Exception:
            pass
    try:
        career_stats = await stats_provider.get_career_stats(player_id)
    except Exception:
        pass

    latest_team_id = getattr(season_stats, "latest_team_id", None)
    if season_stats and season_stats.is_traded and latest_team_id:
        if "troster_0" in back_to or "team_roster:0" in back_to:
            conf = "West" if "West" in back_to else "East"
            back_to = f"troster_{latest_team_id}_{conf}"

    target_season = None
    if season_stats and season_stats.season:
        target_season = season_stats.season
    elif not bio.is_active:
        try:
            seasons_list = await stats_provider.get_seasons_list(player_id)
            if seasons_list:
                target_season = seasons_list[0].season_id
        except Exception:
            pass

    if not is_current():
        return
    text = format_bio_summary(
        bio,
        season_stats=season_stats,
        career_stats=career_stats,
        adv_stats=adv_stats,
    )
    if bio.is_active:
        from bot.services.finance import read_finance, money, source_note
        from bot.services.local_stats_provider import current_season
        ledger = await read_finance(current_season())
        contract = next((c for c in ledger.contracts if c.player_id == player_id and c.status == "active"), None) if ledger else None
        if contract:
            year = next((y for y in contract.years if y.season == ledger.season), None)
            text += f"\n\n💰 Контракт: {money(contract.total_value)} · сезон {ledger.season}: {money(year.salary if year else None)}\n{source_note(ledger)}"
        else:
            text += "\n\n💰 Контракт: подтверждённые данные пока не загружены."
    keyboard = get_player_card_kb(
        player_id=player_id,
        is_active=bio.is_active,
        back_to=back_to,
        latest_team_id=latest_team_id,
        season=target_season,
    )

    preview_opts = None
    if player_id > 0:
        media_url = build_player_headshot_url(player_id)
        photo_prefix, preview_opts = build_zero_payload_preview(media_url)
        text = photo_prefix + text

    if is_edit:
        from types import SimpleNamespace
        await edit_screen(SimpleNamespace(message=target_message), text, keyboard, preview_opts)
        return

    # Send new card with Zero-Payload Link Preview (no heavy send_photo)
    try:
        if hasattr(target_message, "answer"):
            await target_message.answer(
                text=text,
                reply_markup=keyboard,
                link_preview_options=preview_opts,
            )
        elif hasattr(target_message, "send_message"):
            await target_message.send_message(
                text=text,
                reply_markup=keyboard,
                link_preview_options=preview_opts,
            )
    except Exception as e:
        logger.info(f"Zero-payload preview send failed ({e}), falling back to standard text.")
        await target_message.answer(text=text, reply_markup=keyboard)


# Legacy handler for compatibility with player_{id} button callbacks
@router.callback_query(F.data.startswith("player_"))
async def handle_legacy_player_select(
    callback: CallbackQuery,
    player_repo: Optional[PlayerRepository] = None
) -> None:
    """Handle click on search result player button."""
    try:
        player_id = int(callback.data.split("_")[1])
    except (IndexError, ValueError):
        await callback.answer("Некорректный ID игрока.", show_alert=True)
        return

    await callback.answer()
    try:
        await send_player_card(callback.message, player_id=player_id, is_edit=False)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")


# Primary typed navigation handler
@router.callback_query(PlayerNavCallback.filter())
@screen_request
async def handle_player_nav_callback(
    callback: CallbackQuery,
    callback_data: PlayerNavCallback,
    state: Optional[FSMContext] = None,
    session: Optional[AsyncSession] = None,
) -> None:
    """Handle 5-branch navigation interactions within player card."""
    player_id = callback_data.player_id
    action = callback_data.action
    back_to = callback_data.back_to
    if callback_data.action == "contract":
        from bot.services.finance import read_finance, contract_text
        from bot.services.local_stats_provider import current_season
        ledger = await read_finance(current_season())
        contracts = [c for c in ledger.contracts if c.player_id == player_id and c.status in ("active", "upcoming")] if ledger else []
        text = "\n\n".join(contract_text(c, ledger) for c in contracts) if contracts else "💰 Подтверждённые данные о текущем контракте пока не загружены."
        await safe_edit_content(callback, text, get_back_to_card_kb(player_id, back_to=back_to))
        return


    try:
        if action == "card":
            await send_player_card(callback.message, player_id=player_id, is_edit=True, back_to=back_to)

        elif action == "current":
            bio = await stats_provider.get_player_bio(player_id)
            current_stats = await stats_provider.get_current_season_stats(player_id)
            text = format_season_detail(bio, current_stats)
            await safe_edit_content(callback, text, get_back_to_card_kb(player_id, back_to=back_to))

        elif action == "career":
            bio = await stats_provider.get_player_bio(player_id)
            career_stats = await stats_provider.get_career_stats(player_id)
            text = format_career_view(bio, career_stats)
            await safe_edit_content(callback, text, get_back_to_card_kb(player_id, back_to=back_to))

        elif action == "seasons":
            bio = await stats_provider.get_player_bio(player_id)
            local_rows = await SeasonRosterRepository(session).get_player_season_appearances(player_id) if session else []
            local_seasons: dict[str, PlayerSeasonSummaryDTO] = {}
            grouped: dict[str, list] = {}
            for row in local_rows:
                grouped.setdefault(row.season, []).append(row)
            for season_id, rows in grouped.items():
                teams = sorted({row.team_tri for row in rows})
                local_seasons[season_id] = PlayerSeasonSummaryDTO(
                    season_id=season_id,
                    team_abbreviation="/".join(teams) if teams else "NBA",
                    gp=sum(row.games_played for row in rows),
                    is_traded=len(teams) > 1,
                    traded_teams=teams if len(teams) > 1 else [],
                )
            try:
                remote_seasons = await stats_provider.get_seasons_list(player_id)
            except Exception:
                remote_seasons = []
            season_map = {item.season_id: item for item in (remote_seasons or [])}
            for season_id, local in local_seasons.items():
                remote = season_map.get(season_id)
                season_map[season_id] = (
                    remote.model_copy(update={
                        "team_abbreviation": local.team_abbreviation,
                        "gp": local.gp,
                        "is_traded": local.is_traded,
                        "traded_teams": local.traded_teams,
                    })
                    if remote else local
                )
            seasons = sorted(season_map.values(), key=lambda item: item.season_id, reverse=True)
            text = f"🗓 <b>Карьерные сезоны: {bio.name}</b>\nВыберите сезон для подробностей:"
            if not seasons:
                text += "\n\nЛокальные данные сезонов пока не найдены."
            kb = get_seasons_paginator_kb(player_id, seasons, page=callback_data.page, back_to=back_to)
            await safe_edit_content(callback, text, kb)

        elif action == "season_detail":
            season_id = callback_data.sub_key
            if state is not None:
                origin_key = f'{player_id}:{season_id}'
                origins = dict((await state.get_data()).get('season_detail_origins', {}))
                if back_to:
                    origins.pop(origin_key, None)
                    origins[origin_key] = back_to
                    origins = dict(list(origins.items())[-20:])
                    await state.update_data(season_detail_origins=origins)
                else:
                    back_to = origins.get(origin_key, '')
            bio = await stats_provider.get_player_bio(player_id)
            local_rows = (
                await SeasonRosterRepository(session).get_player_teams(player_id, season_id, "Regular Season")
                if session else []
            )
            season_detail = await stats_provider.get_season_detail(player_id, season_id)
            advanced = await stats_provider.get_advanced_stats(player_id, season=season_id)
            text = format_full_season_detail(bio, season_detail, advanced, local_rows)
            pages = season_report_pages(text)
            page = max(1,min(callback_data.page,len(pages)))
            from bot.keyboards.player import get_season_detail_kb
            await safe_edit_content(callback, pages[page-1], get_season_detail_kb(
                player_id,season_id,page,len(pages),back_to))

        elif action == "gamelog":
            season_sub = callback_data.sub_key or "regular"
            season_type = ("Pre Season" if "pre" in season_sub.lower() else
                           "Playoffs" if "playoff" in season_sub.lower() else "Regular Season")
            bio = await stats_provider.get_player_bio(player_id)
            if bio is not None and bio.is_active is False:
                await safe_edit_content(callback,
                    "Game Log доступен для действующих игроков. История завершившего карьеру игрока — в разделе «Сезоны».",
                    get_back_to_card_kb(player_id, back_to=back_to))
                return
            gamelog = await stats_provider.get_game_log(player_id, limit=5, season_type=season_type)
            text = format_game_log(bio, gamelog, season_type=season_type)
            kb = get_gamelog_kb(player_id, season_type=season_type, back_to=back_to)
            await safe_edit_content(callback, text, kb)

        elif action == "advanced":
            bio = await stats_provider.get_player_bio(player_id)
            current_stats = None
            try:
                current_stats = await stats_provider.get_current_season_stats(player_id)
            except StatsServiceUnavailableError:
                pass
            try:
                adv = await stats_provider.get_advanced_stats(player_id)
            except StatsServiceUnavailableError:
                adv = PlayerAdvancedStatsDTO()
            if current_stats is None and isinstance(stats_provider, LocalStatsProvider):
                from bot.database.archive_read_repository import get_player_archive_advanced
                seasons = await stats_provider.get_seasons_list(player_id)
                if seasons:
                    current_stats = await stats_provider.get_season_detail(player_id, seasons[0].season_id)
                    adv = await stats_provider.get_advanced_stats(player_id, season=seasons[0].season_id)
                else:
                    adv = None
            text = format_advanced_stats(bio, adv, current_stats)
            await safe_edit_content(callback, text, get_advanced_stats_kb(player_id, back_to=back_to))

        elif action == "glossary":
            from bot.handlers.glossary import format_glossary_hub
            from bot.keyboards.glossary import get_glossary_overview_kb
            text = format_glossary_hub()
            kb = get_glossary_overview_kb(back_player_id=player_id, back_to=back_to)
            await safe_edit_content(callback, text, kb)

        elif action in ("ai_insight", "ai_insights", "ai_seasons"):
            bio = await stats_provider.get_player_bio(player_id)
            try:
                raw_seasons = await stats_provider.get_seasons_list(player_id)
            except Exception:
                raw_seasons = []

            # Exclude 'TOT', 'Career' and ensure unique season_id
            clean_seasons = []
            seen_ids = set()
            for s in raw_seasons:
                sid = (s.season_id or "").strip()
                if not sid or sid.upper() in ("TOT", "CAREER", "N/A"):
                    continue
                if sid not in seen_ids:
                    seen_ids.add(sid)
                    clean_seasons.append(s)

            if not clean_seasons:
                seasons = []
            else:
                # Ensure newest seasons first (e.g. 2023-24, 2022-23...)
                def parse_season_year(s_obj):
                    try:
                        return int(s_obj.season_id.split("-")[0])
                    except Exception:
                        return 0
                clean_seasons.sort(key=parse_season_year, reverse=True)
                seasons = clean_seasons

            text = (
                f"🧠 <b>AI LAB: ВЫБОР СЕЗОНА</b>\n"
                + (f"Выберите сезон для расчета аналитического профиля <b>{bio.name}</b>:"
                   if seasons else f"Подтверждённые сезоны <b>{bio.name}</b> пока недоступны.")
            )
            kb = get_ai_seasons_paginator_kb(
                player_id=player_id,
                seasons=seasons,
                page=callback_data.page,
                back_to=back_to,
            )
            await safe_edit_content(callback, text, kb)

        elif action == "ai_season_select":
            from bot.loader import ai_analytics_service
            bio = await stats_provider.get_player_bio(player_id)
            season_id = callback_data.season or callback_data.sub_key or "2024-25"
            payload = await ai_analytics_service.get_ai_insight(player_id, season=season_id)
            text = format_ai_analytics_screen(payload, player_name=bio.name)
            kb = get_player_ai_insight_kb(player_id, back_to=back_to, season=season_id)
            await safe_edit_content(callback, text, kb)

        elif action == "back_search":
            if callback.message:
                await callback.message.answer(
                    "🔍 Введите имя или фамилию игрока (например, <i>Curry</i> или <i>Леброн</i>):"
                )

        elif action == "menu":
            if state:
                await state.clear()
            from bot.keyboards.common import get_main_menu_kb_for_user
            user_id = callback.from_user.id if callback.from_user else None
            reply_kb = await get_main_menu_kb_for_user(user_id=user_id, session=session)
            if callback.message:
                await callback.message.answer(
                    "🏠 Главное меню NBA Stats Bot:",
                    reply_markup=reply_kb,
                )

    except StatsServiceUnavailableError as exc:
        await show_error(callback, callback_data)
    except Exception as exc:
        logger.error(f"Unexpected error in player callback {callback_data}: {exc}", exc_info=True)
        await show_error(callback, callback_data)


# Alias for backward compatibility
handle_player_callback = handle_player_nav_callback


