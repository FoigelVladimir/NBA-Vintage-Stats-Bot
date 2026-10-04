"""Handlers and visual formatting for interactive player cards and statistics branches."""
import logging
from typing import Any, Optional

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, LinkPreviewOptions
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.repositories.player import PlayerRepository
from bot.presentation.media_preview import (
    build_player_headshot_url,
    build_zero_payload_preview,
)
from bot.keyboards import (
    PlayerNavCallback,
    get_advanced_stats_kb,
    get_back_to_card_kb,
    get_gamelog_kb,
    get_player_card_kb,
    get_player_rating_kb,
    get_seasons_paginator_kb,
)
from bot.presentation.grid_formatter import (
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
)
from bot.services.base_stats_provider import BaseStatsProvider, StatsServiceUnavailableError
from bot.services.nba_api_adapter import NBAApiAdapter

logger = logging.getLogger(__name__)

router = Router(name="player_router")
stats_provider: BaseStatsProvider = NBAApiAdapter()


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

    status_emoji = "🟢" if bio.is_active else "⚪"
    status_text = "Активен в NBA" if bio.is_active else "Завершил карьеру"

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
        metrics = FeatureExtractor.extract_official_metrics(season_stats, adv_stats)
        pm_str = format_plus_minus(metrics.plus_minus_per_game)
        ts_str = format_pct_val(metrics.true_shooting_pct)
        efg_str = format_pct_val(metrics.effective_fg_pct)
        gmsc_str = f"{metrics.game_score:.1f}" if metrics.game_score is not None else "—"
        ast_tov_str = f"{metrics.ast_to_tov_ratio:.1f}" if metrics.ast_to_tov_ratio is not None else "—"
        usg_val = getattr(adv_stats, "usg_pct", None) if adv_stats else None
        if usg_val is None and adv_stats and getattr(adv_stats, "true_usage", 0.0) > 0:
            usg_val = getattr(adv_stats, "true_usage", None)
        if usg_val is None and metrics.usage_pct is not None:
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

    return "\n".join(lines)


def format_player_accolades_block(accolades: Any) -> list[str]:
    """Format career accolades and rings showcase block for player card."""
    has_any = (
        bool(getattr(accolades, "championships", None))
        or getattr(accolades, "mvp_count", 0) > 0
        or getattr(accolades, "finals_mvp_count", 0) > 0
        or getattr(accolades, "dpoy_count", 0) > 0
        or bool(getattr(accolades, "roty_year", None))
        or getattr(accolades, "sixth_man_count", 0) > 0
        or bool(getattr(accolades, "mip_year", None))
        or getattr(accolades, "clutch_poy_count", 0) > 0
        or getattr(accolades, "all_nba_1st", 0) > 0
        or getattr(accolades, "all_nba_2nd", 0) > 0
        or getattr(accolades, "all_nba_3rd", 0) > 0
        or getattr(accolades, "all_def_1st", 0) > 0
        or getattr(accolades, "all_def_2nd", 0) > 0
        or getattr(accolades, "all_rookie_1st", False)
        or getattr(accolades, "all_star_appearances", 0) > 0
        or getattr(accolades, "all_star_mvp_count", 0) > 0
    )
    if not has_any:
        return []

    lines = ["🏆 <b>Карьерные достижения:</b>"]

    # 1. Championships
    champs = getattr(accolades, "championships", [])
    if champs:
        lines.append(f"• {len(champs)}× Чемпион NBA ({', '.join(champs)})")

    # 2. MVPs
    mvp_parts = []
    if getattr(accolades, "mvp_count", 0) > 0:
        mvp_parts.append(f"{accolades.mvp_count}× MVP лиги")
    if getattr(accolades, "finals_mvp_count", 0) > 0:
        mvp_parts.append(f"{accolades.finals_mvp_count}× MVP Финала")
    if mvp_parts:
        lines.append(f"• {' │ '.join(mvp_parts)}")

    # 3. Major individual awards
    other_parts = []
    if getattr(accolades, "dpoy_count", 0) > 0:
        other_parts.append(f"{accolades.dpoy_count}× DPOY")
    if getattr(accolades, "sixth_man_count", 0) > 0:
        other_parts.append(f"{accolades.sixth_man_count}× Лучший шестой")
    if getattr(accolades, "clutch_poy_count", 0) > 0:
        other_parts.append(f"{accolades.clutch_poy_count}× Clutch POY")
    if getattr(accolades, "mip_year", None):
        other_parts.append(f"MIP ({accolades.mip_year})")
    if other_parts:
        lines.append(f"• {' │ '.join(other_parts)}")

    # 4. All-NBA teams
    a1 = getattr(accolades, "all_nba_1st", 0)
    a2 = getattr(accolades, "all_nba_2nd", 0)
    a3 = getattr(accolades, "all_nba_3rd", 0)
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
    d1 = getattr(accolades, "all_def_1st", 0)
    d2 = getattr(accolades, "all_def_2nd", 0)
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
    as_apps = getattr(accolades, "all_star_appearances", 0)
    as_mvps = getattr(accolades, "all_star_mvp_count", 0)
    if as_apps > 0:
        mvp_tag = f" ({as_mvps}× MVP)" if as_mvps > 0 else ""
        star_parts.append(f"{as_apps}× All-Star{mvp_tag}")
    if getattr(accolades, "roty_year", None):
        star_parts.append(f"ROTY ({accolades.roty_year})")
    elif getattr(accolades, "all_rookie_1st", False):
        star_parts.append("All-Rookie 1st")
    if star_parts:
        lines.append(f"• {' │ '.join(star_parts)}")

    return lines


# Public alias for player card formatting
format_player_card_text = format_bio_summary


def format_career_view(bio: PlayerBioDTO, career: PlayerCareerStatsDTO) -> str:
    """Format full career statistics summary."""
    lines = [
        f"🏆 <b>Карьера в NBA: {bio.name}</b>",
        f"Всего сезонов и матчей (GP): <b>{career.gp_total}</b>",
        f"Всего игрового времени (MIN): <b>{int(career.min_total):,} мин.</b>",
        "",
        "📈 <b>Средние показатели за карьеру (Per Game):</b>",
        f"• Очки (PTS): <b>{career.pts_per_game:.1f}</b>",
        f"• Подборы (REB): <b>{career.reb_per_game:.1f}</b>",
        f"• Передачи (AST): <b>{career.ast_per_game:.1f}</b>",
        f"• Перехваты (STL): <b>{career.stl_per_game:.1f}</b>",
        f"• Блок-шоты (BLK): <b>{career.blk_per_game:.1f}</b>",
        f"• Минуты (MIN): <b>{career.min_per_game:.1f}</b>",
        f"• Точность бросков (FG%): <b>{format_pct_val(career.fg_pct, allow_zero_without_attempts=False).strip()}</b>",
        f"• 3-очковые броски (3PT%): <b>{format_pct_val(career.fg3_pct, allow_zero_without_attempts=False).strip()}</b>",
        f"• Штрафные броски (FT%): <b>{format_pct_val(career.ft_pct, allow_zero_without_attempts=False).strip()}</b>",
        "",
        "📊 <b>Суммарные показатели (Career Totals):</b>",
        f"• Очки: <b>{int(career.pts_total):,}</b>",
        f"• Подборы: <b>{int(career.reb_total):,}</b>",
        f"• Передачи: <b>{int(career.ast_total):,}</b>",
        f"• Перехваты: <b>{int(career.stl_total):,}</b>",
        f"• Блок-шоты: <b>{int(career.blk_total):,}</b>",
    ]
    return "\n".join(lines)


def format_season_detail(bio: PlayerBioDTO, season: PlayerSeasonStatsDTO) -> str:
    """Format detailed view for a single historical season."""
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

    lines = [
        f"🗓 <b>Сезон {season.season}: {bio.name} ({team_lbl})</b>",
        f"Матчей сыграно (GP): <b>{season.gp}</b>",
        "",
        "📈 <b>Средняя статистика за матч:</b>",
        f"• Очки (PTS): <b>{season.pts_per_game:.1f}</b>",
        f"• Подборы (REB): <b>{reb_val}</b>",
        f"• Передачи (AST): <b>{season.ast_per_game:.1f}</b>",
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
    if entries and entries[0].season_id:
        slice_badge = f"🏆 Плей-офф {entries[0].season_id}" if is_po else f"🏀 Регулярка {entries[0].season_id}"
    else:
        slice_badge = "🏆 Матчи Плей-офф" if is_po else "🏀 Регулярный чемпионат"

    if not bio.is_active:
        header_title = f"📜 <b>ЗАКЛЮЧИТЕЛЬНЫЕ МАТЧИ КАРЬЕРЫ: {bio.name}</b>"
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
        badge = e.game_badge or ("🏆 ПО" if is_po else "🏀 РЕГ")
        fg_str = f"{int(round(e.fg_pct * 100))}%" if e.fg_pct else "0%"

        lines.append(f"• <b>{header_text}</b>")
        lines.append(f"└ {badge} | {e.pts} PTS • {e.reb} REB • {e.ast} AST │ FG {fg_str}")
        if e.series_status:
            lines.append(f"  └ <i>{e.series_status}</i>")

    return "\n".join(lines)


def format_advanced_stats(
    bio: PlayerBioDTO,
    adv: PlayerAdvancedStatsDTO,
    season_stats: Optional[PlayerSeasonStatsDTO] = None,
) -> str:
    """Format verified official NBA and Basketball-Reference metrics with On/Off differential."""
    from bot.analytics.feature_extractor import FeatureExtractor

    if season_stats:
        metrics = FeatureExtractor.extract_official_metrics(season_stats, adv)
    else:
        dummy_season = PlayerSeasonStatsDTO(
            season="2024-25",
            gp=50,
            pts_per_game=25.0,
            reb_per_game=7.0,
            ast_per_game=7.0,
            stl_per_game=1.2,
            blk_per_game=0.6,
            tov_per_game=2.5,
            fg_pct=adv.efg_pct or 0.50,
            fg3_pct=0.38,
            ft_pct=0.85,
        )
        metrics = FeatureExtractor.extract_official_metrics(dummy_season, adv)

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

    season_label = getattr(season_stats, "season", "2024-25")
    team_name = bio.team_name or "NBA"
    if season_stats and season_stats.is_traded:
        team_name = format_traded_team_label(season_stats.team_abbreviation, season_stats.traded_teams)

    usg_val = getattr(adv, "usg_pct", None) if adv else None
    if usg_val is None and adv and getattr(adv, "true_usage", 0.0) > 0:
        usg_val = getattr(adv, "true_usage", None)
    if usg_val is None and metrics.usage_pct is not None:
        usg_val = metrics.usage_pct
    usg_str = format_pct_val(usg_val)

    lines = [
        f"📈 <b>ОФИЦИАЛЬНАЯ РАСШИРЕННАЯ СТАТИСТИКА: {bio.name}</b>",
        f"Сезон: {season_label} | {team_name}",
        "",
        "🎯 <b>Эффективность бросков:</b>",
        f"├ True Shooting (TS%):      <b>{ts_pct_str}</b> (Лига: ~57.5%)",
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
    return "\n".join(lines)


def format_ai_insight(bio: PlayerBioDTO, payload: Optional[AIAnalyticsPayloadDTO] = None) -> str:
    """Format AI Lab screen cleanly isolated from official statistics."""
    lines = [
        "🧠 <b>НЕЙРОСЕТЕВОЙ АНАЛИЗ (AI LAB)</b>",
        f"Игрок: <b>{bio.name}</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        "<b>Статус:</b> Модуль отключен до этапа обучения собственной LLM.",
        "",
        "<b>Запланированный функционал:</b>",
        "• Комплексный объективный Power Rating на базе нейросети.",
        "• Персональный скаутинг-отчет по игроку.",
        "• Сравнение эффективности с историческими аналогами.",
    ]
    return "\n".join(lines)


async def safe_edit_content(
    callback: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup,
    link_preview_options: Optional[LinkPreviewOptions] = None,
) -> None:
    """Seamlessly edit message text or caption without duplicating messages."""
    if not callback.message:
        return

    try:
        # If original message was a photo with caption
        if callback.message.photo:
            await callback.message.edit_caption(
                caption=text,
                reply_markup=reply_markup,
            )
        else:
            kwargs = {"text": text, "reply_markup": reply_markup}
            if link_preview_options is not None:
                kwargs["link_preview_options"] = link_preview_options
            await callback.message.edit_text(**kwargs)
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            pass  # Content unchanged, safe ignore
        else:
            logger.warning(f"Error editing message content: {e}")
            kwargs = {"text": text, "reply_markup": reply_markup}
            if link_preview_options is not None:
                kwargs["link_preview_options"] = link_preview_options
            await callback.message.answer(**kwargs)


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

    text = format_bio_summary(
        bio,
        season_stats=season_stats,
        career_stats=career_stats,
        adv_stats=adv_stats,
    )
    keyboard = get_player_card_kb(
        player_id=player_id,
        is_active=bio.is_active,
        back_to=back_to,
        latest_team_id=latest_team_id,
        season=target_season,
    )

    media_url = build_player_headshot_url(player_id)
    photo_prefix, preview_opts = build_zero_payload_preview(media_url)
    text = photo_prefix + text

    if is_edit:
        try:
            if hasattr(target_message, "edit_text"):
                await target_message.edit_text(
                    text=text,
                    reply_markup=keyboard,
                    link_preview_options=preview_opts,
                )
                return
            elif hasattr(target_message, "edit_caption"):
                await target_message.edit_caption(caption=text, reply_markup=keyboard)
                return
        except Exception:
            pass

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

    await callback.answer()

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
            seasons = await stats_provider.get_seasons_list(player_id)
            text = f"🗓 <b>Карьерные сезоны: {bio.name}</b>\nВыберите сезон для подробностей:"
            kb = get_seasons_paginator_kb(player_id, seasons, page=callback_data.page, back_to=back_to)
            await safe_edit_content(callback, text, kb)

        elif action == "season_detail":
            season_id = callback_data.sub_key
            bio = await stats_provider.get_player_bio(player_id)
            season_detail = await stats_provider.get_season_detail(player_id, season_id)
            text = format_season_detail(bio, season_detail)
            await safe_edit_content(callback, text, get_back_to_card_kb(player_id, back_to=back_to))

        elif action == "gamelog":
            season_sub = callback_data.sub_key or "regular"
            season_type = "Playoffs" if "playoff" in season_sub.lower() else "Regular Season"
            bio = await stats_provider.get_player_bio(player_id)
            gamelog = await stats_provider.get_game_log(player_id, limit=5, season_type=season_type)
            text = format_game_log(bio, gamelog, season_type=season_type)
            kb = get_gamelog_kb(player_id, season_type=season_type, back_to=back_to)
            await safe_edit_content(callback, text, kb)

        elif action == "advanced":
            bio = await stats_provider.get_player_bio(player_id)
            current_stats = None
            if bio.is_active:
                try:
                    current_stats = await stats_provider.get_current_season_stats(player_id)
                except Exception:
                    pass
            adv = await stats_provider.get_advanced_stats(player_id)
            text = format_advanced_stats(bio, adv, current_stats)
            await safe_edit_content(callback, text, get_advanced_stats_kb(player_id, back_to=back_to))

        elif action == "glossary":
            from bot.handlers.glossary import format_glossary_hub
            from bot.keyboards.glossary import get_glossary_overview_kb
            text = format_glossary_hub()
            kb = get_glossary_overview_kb(back_player_id=player_id, back_to=back_to)
            await safe_edit_content(callback, text, kb)

        elif action == "ai_insight":
            from bot.loader import ai_analytics_service
            bio = await stats_provider.get_player_bio(player_id)
            payload = await ai_analytics_service.get_ai_insight(player_id)
            text = format_ai_insight(bio, payload)
            await safe_edit_content(callback, text, get_back_to_card_kb(player_id, back_to=back_to))

        elif action == "back_search":
            if callback.message:
                await callback.message.answer(
                    "🔍 Введите имя или фамилию игрока (например, <i>Curry</i> или <i>Леброн</i>):"
                )

        elif action == "rating":
            season_id = callback_data.sub_key or "2024-25"
            await render_player_rating_view(
                callback=callback,
                player_id=player_id,
                season_id=season_id,
                back_to=back_to,
                session=session,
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
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
    except Exception as exc:
        logger.error(f"Unexpected error in player callback {callback_data}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Произошла ошибка при получении данных. Попробуйте позже.")


async def render_player_rating_view(
    callback: CallbackQuery,
    player_id: int,
    season_id: str,
    back_to: str = "",
    session: Optional[AsyncSession] = None,
) -> None:
    """Resolve player stats, compute era-adjusted percentile rating, and render rating card."""
    from bot.database.repositories.league_context_repository import LeagueContextRepository
    from bot.services.percentile_rating_service import PercentileRatingService

    bio = await stats_provider.get_player_bio(player_id)

    # Determine authentic season if season_id is generic or not set
    if not season_id or season_id in ("career", "latest", "default"):
        if bio.is_active:
            season_id = "2024-25"
        else:
            try:
                seasons = await stats_provider.get_seasons_list(player_id)
                season_id = seasons[0].season_id if seasons else "1995-96"
            except Exception:
                season_id = "1995-96"

    # Fetch season stats
    season_stats = None
    try:
        season_stats = await stats_provider.get_season_detail(player_id, season_id)
    except Exception:
        pass

    if not season_stats or (season_stats.gp or 0) == 0:
        if bio.is_active:
            try:
                season_stats = await stats_provider.get_current_season_stats(player_id)
            except Exception:
                pass

    if not season_stats:
        # Fallback to career stats wrapped in season stats DTO
        career = None
        try:
            career = await stats_provider.get_career_stats(player_id)
        except Exception:
            pass
        pts = career.pts_per_game if career else (getattr(bio, "pts_career", None) or 15.0)
        reb = career.reb_per_game if career else (getattr(bio, "reb_career", None) or 5.0)
        ast = career.ast_per_game if career else (getattr(bio, "ast_career", None) or 3.0)
        gp = career.gp_total if career else (getattr(bio, "gp_career", None) or 82)
        season_stats = PlayerSeasonStatsDTO(
            season=season_id,
            gp=gp,
            pts_per_game=pts,
            reb_per_game=reb,
            ast_per_game=ast,
            fg_pct=career.fg_pct if career else 0.45,
            ft_pct=career.ft_pct if career else 0.75,
        )

    context_repo = LeagueContextRepository(session) if session else None
    rating_service = PercentileRatingService(context_repo=context_repo)

    league_context = None
    if context_repo:
        league_context = await context_repo.get_by_season(season_id)
        if not league_context:
            league_context = await context_repo.get_or_create_default(season_id)

    rating_dto = await rating_service.get_player_rating(
        player_id=player_id,
        player_name=bio.name,
        season=season_id,
        position=bio.position or "F",
        stats=season_stats,
        context=league_context,
    )

    card_text = format_player_rating_card(rating_dto)
    rating_kb = get_player_rating_kb(player_id, back_to=back_to)
    await safe_edit_content(callback, card_text, rating_kb)


# Dedicated callback handler for [ ⭐ Рейтинг OVR ] button
@router.callback_query(F.data.startswith("player:rating:"))
async def handle_player_rating_callback(
    callback: CallbackQuery,
    session: Optional[AsyncSession] = None,
) -> None:
    """Handle click on ⭐ Рейтинг OVR button."""
    raw_data = callback.data or ""
    parts = raw_data.split(":")
    if len(parts) < 4:
        await callback.answer("Некорректный запрос рейтинга.", show_alert=True)
        return

    try:
        player_id = int(parts[2])
    except ValueError:
        await callback.answer("Некорректный ID игрока.", show_alert=True)
        return

    season_id = parts[3]
    back_to = ":".join(parts[4:]) if len(parts) > 4 else ""

    await callback.answer()
    try:
        await render_player_rating_view(
            callback=callback,
            player_id=player_id,
            season_id=season_id,
            back_to=back_to,
            session=session,
        )
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
    except Exception as exc:
        logger.error(f"Error rendering player rating for {player_id} {season_id}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Не удалось загрузить рейтинг игрока. Попробуйте позже.")

