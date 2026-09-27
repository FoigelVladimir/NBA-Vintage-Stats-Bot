"""Handlers and visual formatting for interactive player cards and statistics branches."""
import logging
from typing import Optional

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup

from bot.database.repositories.player import PlayerRepository
from bot.keyboards import (
    PlayerNavCallback,
    get_back_to_card_kb,
    get_gamelog_kb,
    get_player_card_kb,
    get_seasons_paginator_kb,
)
from bot.presentation import render_bar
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


def format_bio_summary(
    bio: PlayerBioDTO,
    season_stats: Optional[PlayerSeasonStatsDTO] = None,
    career_stats: Optional[PlayerCareerStatsDTO] = None,
) -> str:
    """Format the primary overview card."""
    status_emoji = "🟢" if bio.is_active else "⚪"
    status_text = "Активен в NBA" if bio.is_active else "Завершил карьеру"

    lines = [
        f"👤 <b>{bio.name}</b>  |  #{bio.jersey_number}",
        f"🏀 <b>Команда:</b> {bio.team_name}  |  {bio.position}",
        f"📏 <b>Рост:</b> {bio.height}  |  <b>Вес:</b> {bio.weight}",
        f"🎓 <b>Драфт:</b> {bio.draft}",
        f"{status_emoji} <b>Статус:</b> {status_text}",
        "",
    ]

    if bio.is_active and season_stats and season_stats.gp > 0:
        lines.extend([
            f"📊 <b>Текущий сезон ({season_stats.season}):</b>",
            f"• Игры (GP): <b>{season_stats.gp}</b>  |  Минуты (MIN): <b>{season_stats.min_per_game}</b>",
            f"• Очки (PTS): <b>{season_stats.pts_per_game}</b>  |  Подборы: <b>{season_stats.reb_per_game}</b>  |  Передачи: <b>{season_stats.ast_per_game}</b>",
            f"• Перехваты (STL): <b>{season_stats.stl_per_game}</b>  |  Блоки: <b>{season_stats.blk_per_game}</b>",
            f"• Броски: FG <b>{season_stats.fg_pct*100:.1f}%</b>  |  3PT <b>{season_stats.fg3_pct*100:.1f}%</b>  |  FT <b>{season_stats.ft_pct*100:.1f}%</b>",
        ])
    elif career_stats and career_stats.gp_total > 0:
        lines.extend([
            f"🏆 <b>Итоги карьеры в NBA ({career_stats.gp_total} матчей):</b>",
            f"• Очки (PTS): <b>{career_stats.pts_per_game}</b> в среднем (всего: {int(career_stats.pts_total):,})",
            f"• Подборы (REB): <b>{career_stats.reb_per_game}</b>  |  Передачи (AST): <b>{career_stats.ast_per_game}</b>",
            f"• Броски: FG <b>{career_stats.fg_pct*100:.1f}%</b>  |  3PT <b>{career_stats.fg3_pct*100:.1f}%</b>  |  FT <b>{career_stats.ft_pct*100:.1f}%</b>",
        ])
    else:
        lines.append("<i>Подробная статистика загружается через меню ниже.</i>")

    return "\n".join(lines)


def format_career_view(bio: PlayerBioDTO, career: PlayerCareerStatsDTO) -> str:
    """Format full career statistics summary."""
    lines = [
        f"🏆 <b>Карьера в NBA: {bio.name}</b>",
        f"Всего сезонов и матчей (GP): <b>{career.gp_total}</b>",
        f"Всего игрового времени (MIN): <b>{int(career.min_total):,} мин.</b>",
        "",
        "📈 <b>Средние показатели за карьеру (Per Game):</b>",
        f"• Очки (PTS): <b>{career.pts_per_game}</b>",
        f"• Подборы (REB): <b>{career.reb_per_game}</b>",
        f"• Передачи (AST): <b>{career.ast_per_game}</b>",
        f"• Перехваты (STL): <b>{career.stl_per_game}</b>",
        f"• Блок-шоты (BLK): <b>{career.blk_per_game}</b>",
        f"• Минуты (MIN): <b>{career.min_per_game}</b>",
        f"• Точность бросков (FG%): <b>{career.fg_pct * 100:.1f}%</b>",
        f"• 3-очковые броски (3PT%): <b>{career.fg3_pct * 100:.1f}%</b>",
        f"• Штрафные броски (FT%): <b>{career.ft_pct * 100:.1f}%</b>",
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
    lines = [
        f"🗓 <b>Сезон {season.season}: {bio.name} ({season.team_abbreviation})</b>",
        f"Матчей сыграно (GP): <b>{season.gp}</b>",
        "",
        "📈 <b>Средняя статистика за матч:</b>",
        f"• Очки (PTS): <b>{season.pts_per_game}</b>",
        f"• Подборы (REB): <b>{season.reb_per_game}</b>",
        f"• Передачи (AST): <b>{season.ast_per_game}</b>",
        f"• Перехваты (STL): <b>{season.stl_per_game}</b>",
        f"• Блок-шоты (BLK): <b>{season.blk_per_game}</b>",
        f"• Потери (TOV): <b>{season.tov_per_game}</b>",
        f"• Игровые минуты (MIN): <b>{season.min_per_game}</b>",
        "",
        "🎯 <b>Процент попаданий:</b>",
        f"• С игры (FG%): <b>{season.fg_pct * 100:.1f}%</b>",
        f"• 3-очковые (3PT%): <b>{season.fg3_pct * 100:.1f}%</b>",
        f"• Штрафные (FT%): <b>{season.ft_pct * 100:.1f}%</b>",
    ]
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
    slice_badge = "🏆 Матчи Плей-офф" if is_po else "🏀 Регулярный чемпионат"

    lines = [
        f"📅 <b>ПОСЛЕДНИЕ МАТЧИ: {bio.name}</b>",
        f"Срез: <b>{slice_badge}</b>",
        "",
    ]
    if not entries:
        lines.append("<i>Матчи не найдены для выбранного типа турнира.</i>")
        return "\n".join(lines)

    for e in entries:
        dt = _format_log_date(e.game_date)
        matchup = e.matchup
        tokens = matchup.split()
        if len(tokens) == 3 and ("vs" in tokens[1].lower() or "@" in tokens[1]):
            matchup_clean = f"{tokens[1].replace('.', '')} {tokens[2]}"
        else:
            matchup_clean = matchup

        wl_str = f" ({e.wl})" if e.wl else ""
        badge = e.game_badge or ("🏆 ПО" if is_po else "🏀 РЕГ")
        fg_str = f"{int(round(e.fg_pct * 100))}%" if e.fg_pct else "0%"

        lines.append(f"• <b>{dt} {matchup_clean}{wl_str}</b>")
        lines.append(f"└ {badge} | {e.pts} PTS • {e.reb} REB • {e.ast} AST │ FG {fg_str}")
        if e.series_status:
            lines.append(f"  └ <i>{e.series_status}</i>")

    return "\n".join(lines)


def format_advanced_stats(bio: PlayerBioDTO, adv: PlayerAdvancedStatsDTO) -> str:
    """Format deep advanced analytics profile with visual gauges and zone distribution."""
    ts_pct = adv.ts_pct * 100
    efg_pct = adv.efg_pct * 100
    ts_bar = render_bar(ts_pct, max_val=80.0, length=10)
    efg_bar = render_bar(efg_pct, max_val=80.0, length=10)

    usg_val = adv.true_usage if adv.true_usage > 0 else (adv.usg_pct if adv.usg_pct else 0.0)
    if usg_val >= 30.0:
        usg_tag = "(Элитный объем)"
    elif usg_val >= 25.0:
        usg_tag = "(Высокий объем)"
    elif usg_val >= 20.0:
        usg_tag = "(Основная опция)"
    else:
        usg_tag = "(Ролевой объем)"

    if adv.ast_to_tov >= 2.5:
        ast_tag = "(Высокая надежность)"
    elif adv.ast_to_tov >= 1.8:
        ast_tag = "(Хороший баланс)"
    elif adv.ast_to_tov >= 1.2:
        ast_tag = "(Средний уровень)"
    else:
        ast_tag = "(Повышенный риск)"

    pie_val = adv.pie if adv.pie > 0 else (adv.pie_pct if adv.pie_pct else 0.0)
    if pie_val >= 15.0:
        pie_tag = "(Топ-5% лиги)"
    elif pie_val >= 12.0:
        pie_tag = "(Топ-15% лиги)"
    elif pie_val >= 8.0:
        pie_tag = "(Средний уровень)"
    else:
        pie_tag = "(Ниже среднего)"

    net_str = f"+{adv.net_rating:.1f}" if adv.net_rating > 0 else f"{adv.net_rating:.1f}"
    diff_val = adv.on_court_diff if adv.on_court_diff != 0.0 else adv.plus_minus_per_game
    diff_str = f"+{diff_val:.1f}" if diff_val > 0 else f"{diff_val:.1f}"

    paint = adv.paint_pts_pct
    mid = adv.mid_range_pct
    three = max(0.0, 100.0 - paint - mid) if (paint > 0 or mid > 0) else (adv.fg3_pct * 100 if adv.fg3_pct else 0.0)

    season_display = "2024/25"

    lines = [
        f"📈 <b>ПРОДВИНУТЫЙ ПРОФИЛЬ: {bio.name}</b>",
        f"Сезон {season_display} (Regular)",
        "",
        "🎯 <b>Эффективность атаки:</b>",
        f"├ True Shooting (TS%):   {ts_pct:.1f}% {ts_bar}",
        f"├ Effective FG (eFG%):   {efg_pct:.1f}% {efg_bar}",
        f"├ True Usage:            {usg_val:.1f}% {usg_tag}",
        f"└ AST/TOV Ratio:         {adv.ast_to_tov:.2f} {ast_tag}",
        "",
        "🛡 <b>Влияние на паркете:</b>",
        f"├ Player Impact (PIE):   {pie_val:.1f}% {pie_tag}",
        f"├ Net Rating:            {net_str} очков / 100 влад.",
        f"└ On-Court Differential: {diff_str} (с ним vs без него)",
        "",
        "🏀 <b>Карта набора очков:</b>",
        f"├ Из краски (Paint):     {paint:.0f}%",
        f"├ Средняя дистанция:     {mid:.0f}%",
        f"└ Из-за дуги (3PT):      {three:.0f}%",
    ]
    return "\n".join(lines)


async def safe_edit_content(
    callback: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup
) -> None:
    """Seamlessly edit message text or caption without duplicating messages."""
    if not callback.message:
        return

    try:
        # If original message was a photo with caption
        if callback.message.photo:
            await callback.message.edit_caption(
                caption=text,
                reply_markup=reply_markup
            )
        else:
            await callback.message.edit_text(
                text=text,
                reply_markup=reply_markup
            )
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            pass  # Content unchanged, safe ignore
        else:
            logger.warning(f"Error editing message content: {e}")
            await callback.message.answer(text=text, reply_markup=reply_markup)


async def send_player_card(
    target_message,
    player_id: int,
    is_edit: bool = False,
    back_to: str = ""
) -> None:
    """Fetch player data and render primary card with back_to support."""
    bio = await stats_provider.get_player_bio(player_id)

    season_stats = None
    career_stats = None
    if bio.is_active:
        try:
            season_stats = await stats_provider.get_current_season_stats(player_id)
        except Exception:
            pass
    try:
        career_stats = await stats_provider.get_career_stats(player_id)
    except Exception:
        pass

    text = format_bio_summary(bio, season_stats=season_stats, career_stats=career_stats)
    keyboard = get_player_card_kb(player_id=player_id, is_active=bio.is_active, back_to=back_to)

    if is_edit and hasattr(target_message, "edit_caption"):
        try:
            if target_message.photo:
                await target_message.edit_caption(caption=text, reply_markup=keyboard)
                return
            await target_message.edit_text(text=text, reply_markup=keyboard)
            return
        except Exception:
            pass

    # Send new card with photo attempt
    try:
        await target_message.answer_photo(
            photo=bio.photo_url,
            caption=text,
            reply_markup=keyboard
        )
    except Exception as e:
        logger.info(f"Photo sending failed ({e}), falling back to text format.")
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
    callback_data: PlayerNavCallback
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
            adv = await stats_provider.get_advanced_stats(player_id)
            text = format_advanced_stats(bio, adv)
            await safe_edit_content(callback, text, get_back_to_card_kb(player_id, back_to=back_to))

        elif action == "back_search":
            if callback.message:
                await callback.message.answer(
                    "🔍 Введите имя или фамилию игрока (например, <i>Curry</i> или <i>Леброн</i>):"
                )

        elif action == "menu":
            from bot.keyboards import get_main_keyboard
            if callback.message:
                await callback.message.answer(
                    "🏠 Главное меню NBA Stats Bot:",
                    reply_markup=get_main_keyboard()
                )

    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
    except Exception as exc:
        logger.error(f"Unexpected error in player callback {callback_data}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Произошла ошибка при получении данных. Попробуйте позже.")
