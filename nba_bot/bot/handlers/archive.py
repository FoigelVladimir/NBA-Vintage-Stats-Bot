"""Handlers for the Historical Seasons Archive Hub, All-NBA teams, and All-Star games."""
import logging
from typing import Optional

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.database.repositories.archive import ArchiveRepository
from bot.keyboards import (
    ArchiveNavCallback,
    get_all_nba_kb,
    get_all_star_kb,
    get_decade_seasons_kb,
    get_decades_kb,
    get_main_keyboard,
    get_season_card_kb,
)
from bot.schemas.archive import AllNBATeamDTO, AllStarGameSummaryDTO
from bot.services.base_stats_provider import BaseStatsProvider, StatsServiceUnavailableError
from bot.services.nba_api_adapter import NBAApiAdapter

logger = logging.getLogger(__name__)

router = Router(name="archive_router")
stats_provider: BaseStatsProvider = NBAApiAdapter()


def set_archive_stats_provider(provider: BaseStatsProvider) -> None:
    """Allow injecting a mock or alternate stats provider (useful for tests)."""
    global stats_provider
    stats_provider = provider


async def safe_edit_content(
    callback: CallbackQuery,
    text: str,
    reply_markup=None,
) -> None:
    """Safely edit message text or caption without throwing if unmodified."""
    if not callback.message:
        return
    try:
        if callback.message.photo:
            await callback.message.edit_caption(
                caption=text,
                reply_markup=reply_markup,
            )
        else:
            await callback.message.edit_text(
                text=text,
                reply_markup=reply_markup,
            )
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            pass
        else:
            logger.warning(f"Error editing message content: {e}")
            await callback.message.answer(text=text, reply_markup=reply_markup)


def format_season_card_text(
    season_id: str,
    champion_name: str,
    runner_up_name: str,
    finals_score: str,
    finals_mvp: Optional[str] = None,
    season_mvp: Optional[str] = None,
    scoring_leader: Optional[str] = None,
) -> str:
    """Format primary historical season card matching technical specifications."""
    lines = [
        f"🏆 <b>ИТОГИ СЕЗОНА NBA {season_id}</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"🥇 <b>Чемпион:</b> {champion_name}",
        f"🥈 <b>Финалист:</b> {runner_up_name}",
        f"⚔️ <b>Счет финальной серии:</b> {finals_score}",
        "",
        f"🎖 <b>MVP Финала:</b> {finals_mvp or 'Не вручался'}",
        f"👑 <b>MVP регулярного сезона:</b> {season_mvp or 'Не вручался'}",
        f"🎯 <b>Лидер по очкам:</b> {scoring_leader or 'N/A'}",
    ]
    return "\n".join(lines)


# 1. Main Archive Entry Points
@router.message(F.text.in_({"📦 Архив сезонов", "📜 Архив сезонов"}))
@router.message(Command("archive"))
async def cmd_archive_menu(message: Message) -> None:
    """Open the Historical Archive decades selector."""
    text = (
        "📦 <b>Архив исторических сезонов NBA (1946–2024)</b>\n\n"
        "Исследуйте богатую историю ассоциации: чемпионы, финальные серии, MVP "
        "и символические сборные величайших эпох баскетбола.\n\n"
        "<i>Выберите интересующую вас эпоху:</i>"
    )
    await message.answer(text, reply_markup=get_decades_kb())


@router.callback_query(ArchiveNavCallback.filter(F.action == "menu"))
async def callback_archive_menu(callback: CallbackQuery) -> None:
    """Return to the primary decades selector screen."""
    await callback.answer()
    text = (
        "📦 <b>Архив исторических сезонов NBA (1946–2024)</b>\n\n"
        "<i>Выберите интересующую вас эпоху:</i>"
    )
    await safe_edit_content(callback, text=text, reply_markup=get_decades_kb())


# 2. Decade Seasons Grid
@router.callback_query(ArchiveNavCallback.filter(F.action == "decade"))
async def callback_archive_decade_seasons(
    callback: CallbackQuery,
    callback_data: ArchiveNavCallback,
    archive_repo: ArchiveRepository,
) -> None:
    """Display 3-per-row grid of seasons for the selected decade."""
    await callback.answer()
    decade = callback_data.decade or "2020s"
    seasons = await archive_repo.get_by_decade(decade)

    text = (
        f"📜 <b>Сезоны эпохи {decade}</b>\n\n"
        f"Найдено исторических сезонов в базе: <b>{len(seasons)}</b>\n"
        f"Выберите сезон для просмотра итогов финала, MVP и символических сборных:"
    )
    kb = get_decade_seasons_kb(decade=decade, seasons=seasons)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 3. Season Card
@router.callback_query(ArchiveNavCallback.filter(F.action == "season"))
async def callback_archive_season_card(
    callback: CallbackQuery,
    callback_data: ArchiveNavCallback,
    archive_repo: ArchiveRepository,
) -> None:
    """Display primary historical card for a specific season."""
    await callback.answer()
    season_id = callback_data.season_id or "1995-96"
    decade = callback_data.decade or "1990s"

    season = await archive_repo.get_season(season_id)
    if not season:
        await callback.message.answer(f"⚠️ Сезон {season_id} не найден в архиве.")
        return

    text = format_season_card_text(
        season_id=season.season_id,
        champion_name=season.champion_name,
        runner_up_name=season.runner_up_name,
        finals_score=season.finals_score,
        finals_mvp=season.finals_mvp,
        season_mvp=season.season_mvp,
        scoring_leader=season.scoring_leader,
    )
    kb = get_season_card_kb(season_id=season.season_id, decade=season.decade)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 4. All-NBA Teams
@router.callback_query(ArchiveNavCallback.filter(F.action == "all_nba"))
async def callback_archive_all_nba(
    callback: CallbackQuery,
    callback_data: ArchiveNavCallback,
) -> None:
    """Display All-NBA 1st and 2nd teams with clickable player profiles."""
    await callback.answer()
    season_id = callback_data.season_id or "1995-96"
    decade = callback_data.decade or "1990s"

    try:
        teams = await stats_provider.get_historical_all_nba(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to load All-NBA teams for {season_id}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Ошибка при загрузке символических сборных All-NBA.")
        return

    lines = [
        f"🎖 <b>Символические сборные All-NBA ({season_id})</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    ]
    for team in teams:
        team_title = "🥇 1-я сборная All-NBA:" if team.team_number == 1 else "🥈 2-я сборная All-NBA:"
        lines.append(f"\n<b>{team_title}</b>")
        for p in team.players:
            lines.append(f"• <b>{p.full_name}</b> ({p.position}, {p.team_abbreviation})")

    lines.append("\n<i>Нажмите на игрока ниже, чтобы открыть его карточку:</i>")
    text = "\n".join(lines)
    kb = get_all_nba_kb(season_id=season_id, teams=teams, decade=decade)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 5. All-Star Game Summary
@router.callback_query(ArchiveNavCallback.filter(F.action == "all_star"))
async def callback_archive_all_star(
    callback: CallbackQuery,
    callback_data: ArchiveNavCallback,
) -> None:
    """Display All-Star Game summary, score, and rosters."""
    await callback.answer()
    season_id = callback_data.season_id or "1995-96"
    decade = callback_data.decade or "1990s"

    try:
        summary = await stats_provider.get_all_star_game_summary(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to load All-Star summary for {season_id}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Ошибка при загрузке данных Матча Звезд.")
        return

    lines = [
        f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"🏀 <b>Итоговый счет:</b>",
        f"<b>{summary.team_1_name}</b> {summary.team_1_score} : {summary.team_2_score} <b>{summary.team_2_name}</b>",
        "",
        f"🏆 <b>MVP Матча Звезд:</b> {summary.mvp_name}",
    ]

    if summary.rosters:
        for conf_name, players in summary.rosters.items():
            lines.append(f"\n🌟 <b>Состав {conf_name}:</b>")
            for p in players:
                lines.append(f"• {p.full_name} ({p.team_name})")

    text = "\n".join(lines)
    kb = get_all_star_kb(season_id=season_id, decade=decade)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 6. Global Main Menu Return
@router.callback_query(F.data == "arch_main_menu")
async def callback_arch_global_menu(callback: CallbackQuery) -> None:
    """Return to the global bot menu from archive hub."""
    await callback.answer()
    if callback.message:
        await callback.message.answer(
            "🏠 Главное меню NBA Stats Bot:",
            reply_markup=get_main_keyboard(),
        )


# Exported aliases for testing convenience
callback_all_nba = callback_archive_all_nba
callback_all_star = callback_archive_all_star
callback_archive_decade = callback_archive_decade_seasons
callback_archive_season = callback_archive_season_card
callback_archive_global_menu = callback_arch_global_menu

