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
    get_player_card_kb,
    get_seasons_paginator_kb,
)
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


def format_game_log(bio: PlayerBioDTO, entries: list[GameLogEntryDTO]) -> str:
    """Format boxscores of the last 5 games into readable monospace table."""
    lines = [
        f"📅 <b>Лог последних матчей: {bio.name}</b>",
        "",
    ]
    if not entries:
        lines.append("<i>Данные лога матчей за текущий сезон отсутствуют.</i>")
        return "\n".join(lines)

    lines.append("<code>ДАТА       МАТЧ        ИТОГ    PTS REB AST</code>")
    lines.append("<code>------------------------------------------</code>")
    for e in entries:
        date_short = e.game_date[:10].ljust(10)
        matchup_short = e.matchup[:11].ljust(11)
        wl_short = e.wl[:7].ljust(7)
        pts_s = str(e.pts).rjust(3)
        reb_s = str(e.reb).rjust(3)
        ast_s = str(e.ast).rjust(3)
        lines.append(f"<code>{date_short} {matchup_short} {wl_short} {pts_s} {reb_s} {ast_s}</code>")

    return "\n".join(lines)


def format_advanced_stats(bio: PlayerBioDTO, adv: PlayerAdvancedStatsDTO) -> str:
    """Format advanced analytics with definitions."""
    lines = [
        f"📈 <b>Продвинутая аналитика (Advanced): {bio.name}</b>",
        "",
        "🎯 <b>Эффективность бросков:</b>",
        f"• <b>True Shooting (TS%):</b> <b>{adv.ts_pct * 100:.1f}%</b>",
        f"• <b>Effective Field Goal (eFG%):</b> <b>{adv.efg_pct * 100:.1f}%</b>",
        "",
        "⚙️ <b>Влияние на игру:</b>",
        f"• <b>Usage Rate (USG%):</b> <b>~{adv.usg_pct:.1f}%</b>" if adv.usg_pct else "",
        f"• <b>Player Impact Estimate (PIE):</b> <b>{adv.pie_pct:.1f}%</b>" if adv.pie_pct else "",
        f"• <b>Net Rating:</b> <b>+{adv.net_rating:.1f}</b>" if adv.net_rating and adv.net_rating > 0 else (f"• <b>Net Rating:</b> <b>{adv.net_rating:.1f}</b>" if adv.net_rating else ""),
        f"• <b>+/- за игру:</b> <b>+{adv.plus_minus_per_game:.1f}</b>" if adv.plus_minus_per_game and adv.plus_minus_per_game > 0 else (f"• <b>+/- за игру:</b> <b>{adv.plus_minus_per_game:.1f}</b>" if adv.plus_minus_per_game else ""),
        f"• <b>Передачи к потерям (AST/TOV):</b> <b>{adv.ast_to_tov:.2f}</b>" if adv.ast_to_tov else "",
        "",
        "ℹ️ <b>Справка по терминам:</b>",
        "• <b>TS% (True Shooting)</b> — метрика эффективности всех бросков с игры и со штрафной линии.",
        "• <b>eFG% (Effective FG)</b> — процент попаданий с повышенным весом 3-очковых попаданий (1.5x).",
        "• <b>Net Rating</b> — разница набранных и пропущенных очков команды на 100 владений с игроком.",
    ]
    return "\n".join([line for line in lines if line])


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
            bio = await stats_provider.get_player_bio(player_id)
            gamelog = await stats_provider.get_game_log(player_id, limit=5)
            text = format_game_log(bio, gamelog)
            await safe_edit_content(callback, text, get_back_to_card_kb(player_id, back_to=back_to))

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
