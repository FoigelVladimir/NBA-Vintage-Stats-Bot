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
    BoxScoreNavCallback,
    ScoreboardNavCallback,
    ScoreboardTeamChoiceCallback,
    get_box_score_kb,
    get_game_detail_kb,
    get_scoreboard_kb,
)
from bot.keyboards.team import TEAM_EMOJIS, get_team_card_kb
from bot.presentation.grid_formatter import format_box_score_page, format_scoreboard_view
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
    has_live = any(
        (getattr(g, "status", None) == GameStatus.LIVE or str(getattr(g, "status", "")).lower() == "live")
        for g in (scoreboard.games if scoreboard else [])
    )
    live_header = ""
    if has_live:
        from bot.presentation.grid_formatter import format_live_scoreboard_header
        hdr = format_live_scoreboard_header()
        live_header = f"<code>{hdr}</code>\n"

    text = f"{live_header}<pre>{table_view}</pre>"
    kb = get_scoreboard_kb(scoreboard)
    await message.answer(text, reply_markup=kb)


@router.callback_query(ScoreboardNavCallback.filter(F.action.in_({"date", "refresh"})))
async def callback_scoreboard_nav(
    callback: CallbackQuery,
    callback_data: ScoreboardNavCallback,
) -> None:
    """Handle date switching and refresh on scoreboard."""
    target_date = callback_data.date_str
    is_refresh = callback_data.action == "refresh"

    try:
        scoreboard: ScoreboardDTO = await stats_provider.get_scoreboard(target_date)
    except StatsServiceUnavailableError as exc:
        await callback.answer()
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        await callback.answer()
        logger.error(f"Error loading scoreboard for {target_date}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Не удалось загрузить табло матчей.")
        return

    table_view = format_scoreboard_view(scoreboard)
    has_live = any(
        (getattr(g, "status", None) == GameStatus.LIVE or str(getattr(g, "status", "")).lower() == "live")
        for g in (scoreboard.games if scoreboard else [])
    )
    live_header = ""
    if has_live:
        from bot.presentation.grid_formatter import format_live_scoreboard_header
        hdr = format_live_scoreboard_header()
        live_header = f"<code>{hdr}</code>\n"

    text = f"{live_header}<pre>{table_view}</pre>"
    kb = get_scoreboard_kb(scoreboard)

    try:
        if callback.message:
            if callback.message.photo:
                await callback.message.edit_caption(caption=text, reply_markup=kb)
            else:
                await callback.message.edit_text(text=text, reply_markup=kb)
        await callback.answer()
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            if is_refresh:
                await callback.answer("⚡️ Счет актуален (изменений нет)", show_alert=False)
            else:
                await callback.answer()
        else:
            await callback.answer()
            logger.warning(f"Error editing message content: {e}")
            if callback.message:
                await callback.message.answer(text=text, reply_markup=kb)


@router.callback_query(ScoreboardNavCallback.filter(F.action == "game"))
async def callback_scoreboard_game_detail(
    callback: CallbackQuery,
    callback_data: ScoreboardNavCallback,
) -> None:
    """Open detail screen for a selected game with links to both team cards."""
    await callback.answer()
    target_date = callback_data.date_str
    game_id = callback_data.game_id

    # Track interest in this game for live daemon box-score priority
    if game_id:
        from bot.services.live_daemon import live_daemon
        live_daemon.mark_game_watched(game_id)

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


@router.callback_query(BoxScoreNavCallback.filter())
async def callback_scoreboard_box_score(
    callback: CallbackQuery,
    callback_data: BoxScoreNavCallback,
) -> None:
    """Display paginated team-by-team traditional box score for a selected game."""
    game_id = callback_data.game_id
    team_side = callback_data.team_side  # "home" | "away"
    page = callback_data.page

    if game_id:
        from bot.services.live_daemon import live_daemon
        live_daemon.mark_game_watched(game_id)

    try:
        box_score = await stats_provider.get_game_box_score(game_id)
    except StatsServiceUnavailableError as exc:
        await callback.answer(f"⚠️ {exc}", show_alert=True)
        return
    except Exception as exc:
        logger.error(f"Error fetching box score for game {game_id}: {exc}", exc_info=True)
        await callback.answer("⚠️ Не удалось загрузить протокол матча.", show_alert=True)
        return

    # For scheduled games, display informative pop-up alert
    if str(box_score.status).lower() == "scheduled":
        await callback.answer("⏳ Протокол матча будет доступен после начала игры.", show_alert=True)
        return

    await callback.answer()

    team_box = box_score.home_team if team_side == "home" else box_score.away_team
    per_page = 5
    total_players = len(team_box.all_players)
    total_pages = max(1, (total_players + per_page - 1) // per_page) if total_players > 0 else 1
    current_page = max(1, min(page, total_pages))

    start_idx = (current_page - 1) * per_page
    end_idx = start_idx + per_page
    current_players = team_box.all_players[start_idx:end_idx]

    table_view = format_box_score_page(team_box, page=current_page, per_page=per_page, width=28)
    text = f"<pre>{table_view}</pre>"
    kb = get_box_score_kb(
        game_box=box_score,
        current_side=team_side,
        current_page=current_page,
        total_pages=total_pages,
        current_players=current_players,
    )
    await safe_edit_content(callback, text=text, reply_markup=kb)
