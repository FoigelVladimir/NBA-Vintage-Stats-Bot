"""Handlers for NBA daily scoreboard, game schedules, and live matches."""
import logging
from typing import Optional

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.database.repositories.team import TeamRepository
from bot.database.repositories.user_preference_repository import UserPreferenceRepository
from bot.keyboards.scoreboard import (
    ScoreboardNavCallback,
    ScoreboardTeamChoiceCallback,
    get_game_detail_kb,
    get_scoreboard_kb,
)
from bot.keyboards.team import TEAM_EMOJIS, get_team_card_kb
from bot.presentation.grid_formatter import format_scoreboard_view
from bot.schemas.scoreboard import GameStatus, ScoreboardDTO
from bot.services.base_stats_provider import BaseStatsProvider, StatsServiceUnavailableError
from bot.services.nba_api_adapter import NBAApiAdapter

logger = logging.getLogger(__name__)

router = Router(name="scoreboard_router")
stats_provider: BaseStatsProvider = NBAApiAdapter()


def set_scoreboard_stats_provider(provider: BaseStatsProvider) -> None:
    """Allow injecting a mock or alternate stats provider (useful for tests)."""
    global stats_provider
    stats_provider = provider


async def safe_edit_content(
    callback: CallbackQuery,
    text: str,
    reply_markup=None,
) -> None:
    """Safely edit message caption or text without throwing if unmodified."""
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


@router.message(Command("games"))
@router.message(F.text == "📅 Матчи дня")
async def cmd_scoreboard(message: Message) -> None:
    """Display the NBA games scoreboard for today or a specified date."""
    parts = message.text.strip().split() if message.text else []
    target_date = parts[1] if len(parts) > 1 and parts[1].count("-") == 2 else None

    try:
        scoreboard: ScoreboardDTO = await stats_provider.get_scoreboard(target_date)
    except StatsServiceUnavailableError as exc:
        await message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Error fetching scoreboard: {exc}", exc_info=True)
        await message.answer("⚠️ Не удалось загрузить табло матчей. Попробуйте позже.")
        return

    table_view = format_scoreboard_view(scoreboard)
    text = f"<pre>{table_view}</pre>"
    kb = get_scoreboard_kb(scoreboard)
    await message.answer(text, reply_markup=kb)


@router.callback_query(ScoreboardNavCallback.filter(F.action.in_({"date", "refresh"})))
async def callback_scoreboard_nav(
    callback: CallbackQuery,
    callback_data: ScoreboardNavCallback,
) -> None:
    """Handle date switching and refresh on scoreboard."""
    await callback.answer()
    target_date = callback_data.date_str

    try:
        scoreboard: ScoreboardDTO = await stats_provider.get_scoreboard(target_date)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Error loading scoreboard for {target_date}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Не удалось загрузить табло матчей.")
        return

    table_view = format_scoreboard_view(scoreboard)
    text = f"<pre>{table_view}</pre>"
    kb = get_scoreboard_kb(scoreboard)
    await safe_edit_content(callback, text=text, reply_markup=kb)


@router.callback_query(ScoreboardNavCallback.filter(F.action == "game"))
async def callback_scoreboard_game_detail(
    callback: CallbackQuery,
    callback_data: ScoreboardNavCallback,
) -> None:
    """Open detail screen for a selected game with links to both team cards."""
    await callback.answer()
    target_date = callback_data.date_str
    game_id = callback_data.game_id

    try:
        scoreboard = await stats_provider.get_scoreboard(target_date)
    except Exception as exc:
        logger.error(f"Error fetching scoreboard: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Не удалось загрузить информацию о матче.")
        return

    game = next((g for g in scoreboard.games if g.game_id == game_id), None)
    if not game:
        await callback.message.answer("⚠️ Матч не найден на табло.")
        return

    away_tri = (game.away_team_tri or "AWY")[:3].upper()
    home_tri = (game.home_team_tri or "HOM")[:3].upper()
    away_emoji = TEAM_EMOJIS.get(away_tri, "🏀")
    home_emoji = TEAM_EMOJIS.get(home_tri, "🏀")

    status_str = "Предстоящий матч"
    if game.status == GameStatus.LIVE:
        clock = f" ({game.game_clock})" if game.game_clock else ""
        status_str = f"🟢 В процессе{clock}"
    elif game.status == GameStatus.FINAL:
        ot = f" ({game.game_clock})" if game.game_clock and "ot" in str(game.game_clock).lower() else ""
        status_str = f"🏁 Завершен{ot}"

    lines = [
        f"🏀 <b>МАТЧ NBA — {scoreboard.date_str}</b>",
        "────────────────────────────",
        f"{away_emoji} <b>{game.away_team_name}</b> vs <b>{game.home_team_name}</b> {home_emoji}",
        "",
        f"<b>Статус:</b> {status_str}",
    ]
    if game.away_score is not None and game.home_score is not None:
        lines.append(f"<b>Счет:</b> {away_tri} {game.away_score} — {game.home_score} {home_tri}")
    elif game.start_time_msk:
        lines.append(f"<b>Начало:</b> {game.start_time_msk}")

    if game.arena:
        lines.append(f"<b>Арена:</b> {game.arena}")
    if game.series_note:
        lines.append(f"<b>Серия:</b> {game.series_note}")

    kb = get_game_detail_kb(game, date_str=target_date)
    await safe_edit_content(callback, text="\n".join(lines), reply_markup=kb)


@router.callback_query(ScoreboardTeamChoiceCallback.filter())
async def callback_scoreboard_team_jump(
    callback: CallbackQuery,
    callback_data: ScoreboardTeamChoiceCallback,
    team_repo: TeamRepository,
    user_pref_repo: Optional[UserPreferenceRepository] = None,
) -> None:
    """Jump from scoreboard directly to team card."""
    await callback.answer()
    team_id = callback_data.team_id

    team = await team_repo.get_by_id(team_id)
    if not team:
        await callback.message.answer("⚠️ Команда не найдена.")
        return

    rank, wins, losses, streak, l10 = 1, 0, 0, "N/A", "N/A"
    try:
        standings = await stats_provider.get_standings()
        all_teams = standings.east + standings.west
        entry = next((e for e in all_teams if e.team_id == team_id), None)
        if entry:
            rank = entry.rank
            wins = entry.wins
            losses = entry.losses
            streak = entry.streak
            l10 = entry.l10
    except Exception as exc:
        logger.warning(f"Could not load standings for team {team_id}: {exc}")

    is_fav = False
    if user_pref_repo and callback.from_user:
        pref = await user_pref_repo.get_user_preference(callback.from_user.id)
        if pref and pref.favorite_team_id == team_id:
            is_fav = True

    from bot.handlers.team import format_team_card_text
    text = format_team_card_text(
        team_name=team.full_name,
        abbreviation=team.abbreviation,
        conference=team.conference,
        division=team.division,
        rank=rank,
        wins=wins,
        losses=losses,
        streak=streak,
        l10=l10,
    )
    kb = get_team_card_kb(team_id=team_id, conference=team.conference, is_favorite=is_fav)
    await safe_edit_content(callback, text=text, reply_markup=kb)
