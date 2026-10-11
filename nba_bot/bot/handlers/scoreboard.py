"""Handlers for NBA daily scoreboard, game schedules, and live matches."""
from datetime import datetime, timezone
import logging
from typing import Optional

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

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
from bot.presentation.grid_formatter import (
    format_box_score_page,
    format_game_linescore_table,
    format_scoreboard_view,
)
from bot.schemas.scoreboard import GameScoreEntryDTO, GameStatus, ScoreboardDTO
from bot.services.base_stats_provider import BaseStatsProvider, StatsServiceUnavailableError
from bot.services.local_stats_provider import LocalStatsProvider
from bot.services.refresh_cooldown import RefreshCooldown
from bot.services.live_screen_updates import LiveView, RenderedLiveView, live_screen_updates

refresh_cooldown = RefreshCooldown()

logger = logging.getLogger(__name__)

router = Router(name="scoreboard_router")
stats_provider: BaseStatsProvider = LocalStatsProvider()


def score_time(board: ScoreboardDTO) -> Optional[datetime]:
    """The LIVE header uses the oldest displayed live score, not schedule receipt."""
    stamps = [game.score_fetched_at or board.fetched_at for game in board.games
              if game.status == GameStatus.LIVE]
    if not stamps or any(stamp is None for stamp in stamps):
        return board.fetched_at if not stamps else None
    return min(stamp for stamp in stamps if stamp is not None)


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
    """Display the NBA games scoreboard for today or a specified date with graceful degradation."""
    parts = message.text.strip().split() if message.text else []
    target_date = parts[1] if len(parts) > 1 and parts[1].count("-") == 2 else None

    fallback_mode = False
    scoreboard: Optional[ScoreboardDTO] = None
    try:
        scoreboard = await stats_provider.get_scoreboard(target_date)
    except Exception as exc:
        logger.warning(f"Error fetching live scoreboard ({exc}), switching to offline fallback mode.")
        fallback_mode = True
        effective_date = target_date or datetime.now().strftime("%Y-%m-%d")
        scoreboard = ScoreboardDTO(date_str=effective_date, games=[], total_games=0)

    if fallback_mode or not scoreboard:
        effective_date = target_date or datetime.now().strftime("%Y-%m-%d")
        if not scoreboard:
            scoreboard = ScoreboardDTO(date_str=effective_date, games=[], total_games=0)
        fallback_grid = (
            "│ 📅 МАТЧИ НА СЕГОДНЯ (МСК) │\n"
            "──────────────────────────\n"
            "Не удалось загрузить расписание NBA. Отсутствие матчей не подтверждено."
        )
        text = f"<pre>{fallback_grid}</pre>"
    else:
        table_view = format_scoreboard_view(scoreboard)
        has_live = any(
            (getattr(g, "status", None) == GameStatus.LIVE or str(getattr(g, "status", "")).lower() == "live")
            for g in (scoreboard.games if scoreboard else [])
        )
        live_header = ""
        if has_live:
            from bot.presentation.grid_formatter import format_live_scoreboard_header
            hdr = format_live_scoreboard_header(score_time(scoreboard))
            live_header = f"<code>{hdr}</code>\n"

        text = f"{live_header}<pre>{table_view}</pre>"

    kb = get_scoreboard_kb(scoreboard)
    sent = await message.answer(text, reply_markup=kb)
    if scoreboard and any(game.status == GameStatus.LIVE for game in scoreboard.games):
        live_screen_updates.register(sent.chat.id, sent.message_id,
                                     LiveView("scoreboard", scoreboard.date_str))


@router.callback_query(ScoreboardNavCallback.filter(F.action.in_({"date", "refresh"})))
async def callback_scoreboard_nav(
    callback: CallbackQuery,
    callback_data: ScoreboardNavCallback,
) -> None:
    """Handle date switching and refresh on scoreboard with graceful degradation."""
    target_date = callback_data.date_str
    is_refresh = callback_data.action == "refresh"

    if is_refresh:
        if not refresh_cooldown.allow(callback.from_user.id, "scoreboard:" + target_date):
            await callback.answer("Повторное обновление доступно через 10 секунд.")
            return
        # Invalidate scoreboard cache on refresh
        try:
            if hasattr(stats_provider, "invalidate_scoreboard_cache"):
                await stats_provider.invalidate_scoreboard_cache(target_date)
            if hasattr(stats_provider, "cache") and stats_provider.cache:
                await stats_provider.cache.delete(f"stats:scoreboard:{target_date}")
        except Exception as inv_err:
            logger.debug(f"Error invalidating cache on refresh: {inv_err}")

    fallback_mode = False
    scoreboard: Optional[ScoreboardDTO] = None
    try:
        scoreboard = await stats_provider.get_scoreboard(target_date)
    except Exception as exc:
        logger.warning(f"Error loading scoreboard for {target_date} ({exc}), switching to offline fallback mode.")
        fallback_mode = True
        effective_date = target_date or datetime.now().strftime("%Y-%m-%d")
        scoreboard = ScoreboardDTO(date_str=effective_date, games=[], total_games=0)

    if fallback_mode or not scoreboard:
        effective_date = target_date or datetime.now().strftime("%Y-%m-%d")
        if not scoreboard:
            scoreboard = ScoreboardDTO(date_str=effective_date, games=[], total_games=0)
        fallback_grid = (
            "│ 📅 МАТЧИ НА СЕГОДНЯ (МСК) │\n"
            "──────────────────────────\n"
            "Не удалось загрузить расписание NBA. Отсутствие матчей не подтверждено."
        )
        text = f"<pre>{fallback_grid}</pre>"
    else:
        table_view = format_scoreboard_view(scoreboard)
        has_live = any(
            (getattr(g, "status", None) == GameStatus.LIVE or str(getattr(g, "status", "")).lower() == "live")
            for g in (scoreboard.games if scoreboard else [])
        )
        live_header = ""
        if has_live:
            from bot.presentation.grid_formatter import format_live_scoreboard_header
            hdr = format_live_scoreboard_header(score_time(scoreboard))
            live_header = f"<code>{hdr}</code>\n"

        text = f"{live_header}<pre>{table_view}</pre>"

    kb = get_scoreboard_kb(scoreboard)

    if callback.message and any(game.status == GameStatus.LIVE for game in scoreboard.games):
        live_screen_updates.register(callback.message.chat.id, callback.message.message_id,
            LiveView("scoreboard", scoreboard.date_str), caption=bool(callback.message.photo))
    try:
        if callback.message:
            if callback.message.photo:
                await callback.message.edit_caption(caption=text, reply_markup=kb)
            else:
                await callback.message.edit_text(text=text, reply_markup=kb)
        if is_refresh:
            await callback.answer("Запрошено обновление; показан доступный срез.", show_alert=False)
        else:
            await callback.answer()
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            if is_refresh:
                await callback.answer("Запрошено обновление; показан доступный срез.", show_alert=False)
            else:
                await callback.answer()
        else:
            await callback.answer()
            logger.warning(f"Error editing message content: {e}")
            if callback.message:
                await callback.message.answer(text=text, reply_markup=kb)


@router.callback_query(ScoreboardNavCallback.filter(F.action.in_({"game", "game_refresh"})))
async def callback_scoreboard_game_detail(
    callback: CallbackQuery,
    callback_data: ScoreboardNavCallback,
) -> None:
    """Open detail screen for a selected game with links to both team cards."""
    target_date = callback_data.date_str
    game_id = callback_data.game_id
    if callback_data.action == "game_refresh":
        if not refresh_cooldown.allow(callback.from_user.id, "game:" + game_id):
            await callback.answer("Повторное обновление доступно через 10 секунд.")
            return
        if isinstance(stats_provider, LocalStatsProvider):
            await stats_provider.refresh("get_game_box_score", {"game_id": game_id},
                priority=100, retry_failed=True, respect_retry_at=True)
    await callback.answer()
    if isinstance(stats_provider, LocalStatsProvider):
        target_date = await stats_provider.get_game_date(game_id, target_date)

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
        # Fallback 1: check today's scoreboard if target_date was different
        try:
            today_sb = await stats_provider.get_scoreboard()
            game = next((g for g in today_sb.games if g.game_id == game_id), None)
        except Exception:
            pass

    if not game:
        # Fallback 2: Direct box score synthesis
        try:
            box = await stats_provider.get_game_box_score(game_id)
            if box:
                b_st = getattr(box, "status", "scheduled")
                game_status = GameStatus.FINAL if b_st == "final" else (GameStatus.LIVE if b_st == "live" else GameStatus.SCHEDULED)
                game = GameScoreEntryDTO(
                    game_id=game_id,
                    home_team_id=box.home_team.team_id,
                    home_team_name=box.home_team.team_name,
                    home_team_tri=box.home_team.team_tri,
                    home_score=box.home_team.total_score,
                    away_team_id=box.away_team.team_id,
                    away_team_name=box.away_team.team_name,
                    away_team_tri=box.away_team.team_tri,
                    away_score=box.away_team.total_score,
                    status=game_status,
                    home_periods=getattr(box.home_team, "periods", []) or [],
                    away_periods=getattr(box.away_team, "periods", []) or [],
                    home_ot=getattr(box.home_team, "ot", []) or [],
                    away_ot=getattr(box.away_team, "ot", []) or [],
                )
        except Exception as b_err:
            logger.debug(f"Direct box score fallback error for {game_id}: {b_err}")

    if not game:
        await callback.message.answer("⚠️ Матч не найден на табло.")
        return

    cur_date_str = scoreboard.date_str if (scoreboard and scoreboard.date_str) else target_date
    if isinstance(stats_provider, LocalStatsProvider) and callback_data.action == "game_refresh":
        try:
            await stats_provider.get_game_box_score(game_id)
        except StatsServiceUnavailableError:
            pass  # The queue state remains visible while the saved score is shown.
    text = format_game_detail(game, date_str=cur_date_str)
    kb = get_game_detail_kb(game, date_str=target_date)
    from bot.services.screen_data_status import refresh_pending
    if callback.message and (game.status == GameStatus.LIVE or refresh_pending()):
        live_screen_updates.register(callback.message.chat.id, callback.message.message_id,
            LiveView("game", target_date, game.game_id), caption=bool(callback.message.photo))
    await safe_edit_content(callback, text=text, reply_markup=kb)


def format_game_detail(game: GameScoreEntryDTO, date_str: str) -> str:
    """Format full detail view for a specific NBA game including linescore quarters grid."""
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
        f"🏀 <b>МАТЧ NBA — {date_str}</b>",
        "────────────────────────────",
        f"{away_emoji} <b>{game.away_team_name}</b> VS <b>{game.home_team_name}</b> {home_emoji}",
        "",
        f"<b>Статус:</b> {status_str}",
    ]
    if game.away_score is not None and game.home_score is not None:
        lines.append(f"<b>Счет:</b> {away_tri} {game.away_score} — {game.home_score} {home_tri}")
        if game.score_fetched_at:
            from datetime import timedelta, timezone
            stamp = game.score_fetched_at.astimezone(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M:%S МСК")
            lines.append(f"Счёт получен: {stamp}")
        linescore_table = format_game_linescore_table(game)
        if linescore_table:
            lines.append(f"\n{linescore_table}\n")
    elif game.start_time_msk:
        lines.append(f"<b>Начало:</b> {game.start_time_msk}")

    if game.arena:
        lines.append(f"<b>Арена:</b> {game.arena}")
    if game.series_note:
        lines.append(f"<b>Серия:</b> {game.series_note}")

    return "\n".join(lines).strip()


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

    rank, wins, losses, streak, l10 = None, None, None, "N/A", "N/A"
    conference, division = team.conference, team.division
    if isinstance(stats_provider, LocalStatsProvider):
        try:
            metadata = await stats_provider.get_team_metadata(team_id)
            conference, division = metadata.conference, metadata.division
        except StatsServiceUnavailableError:
            pass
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
        conference=conference,
        division=division,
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
    await callback.answer()
    origin_date = callback_data.date_str
    if isinstance(stats_provider, LocalStatsProvider):
        origin_date = await stats_provider.get_game_date(game_id, origin_date)

    retry_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="🔄 Повторить",
            callback_data=BoxScoreNavCallback(game_id=game_id, team_side=team_side, page=page, action="refresh", date_str=origin_date).pack(),
        )],
        [InlineKeyboardButton(
            text="⬅️ К матчам",
            callback_data=ScoreboardNavCallback(action="date", date_str=origin_date).pack(),
        )],
    ])

    if game_id:
        from bot.services.live_daemon import live_daemon
        live_daemon.mark_game_watched(game_id)

    try:
        if isinstance(stats_provider, LocalStatsProvider):
            if callback_data.action == "refresh":
                if not refresh_cooldown.allow(callback.from_user.id, "box:" + game_id):
                    await callback.answer("Повторное обновление доступно через 10 секунд.")
                    return
                await stats_provider.refresh("get_game_box_score", {"game_id": game_id},
                    priority=100, retry_failed=True)
                if callback.message:
                    live_screen_updates.register(callback.message.chat.id, callback.message.message_id,
                        LiveView("box", origin_date, game_id, team_side, page),
                        caption=bool(callback.message.photo))
            box_score = await stats_provider.get_game_box_score(game_id,
                snapshot_id=None if callback_data.action == "refresh" else callback_data.snapshot_id or None)
        else:
            box_score = await stats_provider.get_game_box_score(game_id)
    except StatsServiceUnavailableError as exc:
        await safe_edit_content(callback, f"⚠️ {exc}", reply_markup=retry_kb)
        return
    except Exception as exc:
        logger.error(f"Error fetching box score for game {game_id}: {exc}", exc_info=True)
        await safe_edit_content(callback, "⚠️ Не удалось загрузить протокол матча. Повторите запрос.", reply_markup=retry_kb)
        return

    # A scheduled box may outlive the scoreboard's transition to LIVE.
    if box_score.status == "scheduled" and hasattr(stats_provider, "cache"):
        for date_key in (box_score.game_date, datetime.now().strftime("%Y-%m-%d")):
            cached_board = await stats_provider.cache.get(f"stats:scoreboard:{date_key}")
            game_on_board = next((g for g in getattr(cached_board, "games", []) if g.game_id == game_id), None)
            if game_on_board and game_on_board.status in (GameStatus.LIVE, GameStatus.FINAL):
                await stats_provider.cache.delete(f"stats:game:{game_id}:boxscore")
                try:
                    box_score = await stats_provider.get_game_box_score(game_id)
                except Exception as exc:
                    logger.warning("Box score refresh failed for %s: %s", game_id, exc)
                    await safe_edit_content(callback, "⚠️ Протокол матча пока недоступен. Повторите запрос.", reply_markup=retry_kb)
                    return
                break

    # Determine whether match is live or has active in-game metrics
    total_pts = (box_score.home_team.total_score or 0) + (box_score.away_team.total_score or 0)
    has_minutes = any(
        getattr(p, "minutes", "") not in ("0:00", "0", "DNP", "", None)
        for p in (box_score.home_team.all_players + box_score.away_team.all_players)
    )
    has_player_pts = any(
        getattr(p, "pts", 0) > 0
        for p in (box_score.home_team.all_players + box_score.away_team.all_players)
    )
    has_live_stats = total_pts > 0 or has_minutes or has_player_pts
    # For scheduled games that have truly not started yet:
    if box_score.status == "scheduled" and not has_live_stats:
        await safe_edit_content(callback, "⏳ Протокол матча будет доступен после начала игры. Повторите запрос позднее.", reply_markup=retry_kb)
        return

    # If game has live stats or is live, ensure status is not stuck at scheduled
    if box_score.status == "scheduled":
        box_score = box_score.model_copy(update={"status": "live"})

    rendered = render_box_view(box_score, team_side, page, date_str=origin_date or box_score.game_date)
    text = rendered.text
    if callback.message and rendered.live:
        live_screen_updates.register(callback.message.chat.id, callback.message.message_id,
            LiveView("box", origin_date or box_score.game_date, game_id, team_side, page),
            caption=bool(callback.message.photo))
    await safe_edit_content(callback, text=text, reply_markup=rendered.reply_markup)


def render_box_view(box_score, team_side: str, page: int, date_str=None) -> RenderedLiveView:
    """Render the same player table for navigation and automatic screen updates."""
    team_box = box_score.home_team if team_side == "home" else box_score.away_team
    per_page = 5
    total_players = len(team_box.all_players)
    total_pages = max(1, (total_players + per_page - 1) // per_page) if total_players > 0 else 1
    current_page = max(1, min(page, total_pages))

    start_idx = (current_page - 1) * per_page
    end_idx = start_idx + per_page
    current_players = team_box.all_players[start_idx:end_idx]

    if not team_box.all_players:
        if box_score.status == "live":
            text = "⏳ Матч идёт, но статистика игроков выбранной команды пока не получена от источника."
        elif box_score.status == "final":
            text = "🏁 Матч завершён, статистика игроков пока недоступна. Обновите протокол позднее."
        else:
            text = "Статистика игроков пока недоступна. Обновите протокол позднее."
    else:
        table_view = format_box_score_page(team_box, page=current_page, per_page=per_page, width=28)
        text = f"<pre>{table_view}</pre>"
    kb = get_box_score_kb(
        game_box=box_score,
        current_side=team_side,
        current_page=current_page,
        total_pages=total_pages,
        current_players=current_players, date_str=date_str,
    )
    from bot.services.screen_data_status import refresh_pending
    return RenderedLiveView(text, kb, box_score.status == "live" or refresh_pending())


async def render_live_view(view: LiveView) -> RenderedLiveView:
    """Only local reads: transport work remains in the durable background queue."""
    from bot.presentation.grid_formatter import format_live_scoreboard_header
    from bot.services.live_daemon import live_daemon

    if view.game_id:
        live_daemon.mark_game_watched(view.game_id)
    game_date = view.game_date
    if view.game_id and isinstance(stats_provider, LocalStatsProvider):
        game_date = await stats_provider.get_game_date(view.game_id, game_date)
    if view.kind == "box":
        box = await stats_provider.get_game_box_score(view.game_id)
        return render_box_view(box, view.side, view.page, date_str=game_date)
    board = await stats_provider.get_scoreboard(game_date)
    if view.kind == "scoreboard":
        live = any(game.status == GameStatus.LIVE for game in board.games)
        header = f"<code>{format_live_scoreboard_header(score_time(board))}</code>\n" if live else ""
        return RenderedLiveView(f"{header}<pre>{format_scoreboard_view(board)}</pre>",
                                get_scoreboard_kb(board), live)
    game = next((game for game in board.games if game.game_id == view.game_id), None)
    if game is None:
        return RenderedLiveView("Матч отсутствует в доступном табло.", get_scoreboard_kb(board), False)
    if isinstance(stats_provider, LocalStatsProvider):
        try:
            await stats_provider.get_game_box_score(view.game_id)
        except StatsServiceUnavailableError:
            pass
    from bot.services.screen_data_status import refresh_pending
    return RenderedLiveView(format_game_detail(game, date_str=board.date_str),
        get_game_detail_kb(game, date_str=game_date), game.status == GameStatus.LIVE or refresh_pending())
