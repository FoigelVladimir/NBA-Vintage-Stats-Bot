"""Handlers for the Teams Hub, rosters, standings, and team statistics."""
from html import escape
from bot.utils.season import current_season

import logging
from typing import Optional

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, LinkPreviewOptions
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.repositories.team import TeamRepository
from bot.presentation.media_preview import (
    build_team_logo_url,
    build_zero_payload_preview,
)
from bot.presentation.grid_formatter import (
    format_team_ratings_preseason_stub,
    format_team_ratings_table,
    format_weight,
)
from bot.database.repositories.user_preference_repository import UserPreferenceRepository
from bot.keyboards import (
    TEAM_EMOJIS,
    TeamNavCallback,
    TeamRatingsCallback,
    get_conference_teams_kb,
    get_main_keyboard,
    get_main_menu_kb_for_user,
    get_standings_kb,
    get_team_card_kb,
    get_team_ratings_kb,
    get_team_ratings_preseason_kb,
    get_team_roster_kb,
    get_team_stats_kb,
    get_teams_hub_kb,
)
from bot.schemas.team import LeagueStandingsDTO, TeamAdvancedStatsDTO, TeamRosterDTO
from bot.services.base_stats_provider import BaseStatsProvider, StatsServiceUnavailableError
from bot.services.local_stats_provider import LocalStatsProvider

from bot.handlers.screen_request import screen_request, is_current, show_error, navigation, edit as edit_screen

logger = logging.getLogger(__name__)

router = Router(name="team_router")
stats_provider: BaseStatsProvider = LocalStatsProvider()


def set_team_stats_provider(provider: BaseStatsProvider) -> None:
    """Allow injecting a mock or alternate stats provider (useful for tests)."""
    global stats_provider
    stats_provider = provider


async def safe_edit_content(
    callback: CallbackQuery,
    text: str,
    reply_markup=None,
    link_preview_options: Optional[LinkPreviewOptions] = None,
) -> None:
    """Safely edit message caption or text without throwing if unmodified."""
    await edit_screen(callback, text, reply_markup, link_preview_options)


def format_team_card_text(
    team_name: str,
    abbreviation: str,
    conference: str,
    division: str,
    rank: int = 1,
    wins: int = 0,
    losses: int = 0,
    streak: str = "N/A",
    l10: str = "N/A",
    team_id: Optional[int] = None,
) -> str:
    """Format team primary card view matching technical specifications."""
    from bot.analytics.rules.championships_history import get_team_championships
    from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry

    if team_id is None:
        team_id = (
            FranchiseLineageRegistry.get_team_id_by_name(team_name)
            or FranchiseLineageRegistry.get_team_id_by_name(abbreviation)
        )

    rings = get_team_championships(team_id) if team_id else []
    if rings:
        champ_line = f"🏆 Чемпион NBA ({len(rings)}): {escape(', '.join(rings))}"
    else:
        champ_line = "🏆 Чемпион NBA: —"

    emoji = TEAM_EMOJIS.get(abbreviation, "🏀")
    conf_ru = "Восточная" if conference.lower() == "east" else "Западная"
    conf_prep = "Востоке" if conference.lower() == "east" else "Западе"

    lines = [
        f"{escape(str(emoji))} <b>{escape(str(team_name.upper()))} ({escape(str(abbreviation))})</b>",
        champ_line,
        f"{conf_ru} конференция | {escape(division)} Division",
        "",
        f"🏆 <b>Текущее положение:</b> #{escape(str(rank))} на {escape(str(conf_prep))} ({escape(str(wins))}-{escape(str(losses))})",
        f"🔥 <b>Серия:</b> {escape(str(streak))} | <b>Последние 10 матчей:</b> {escape(str(l10))}",
    ]
    return "\n".join(lines)


def format_team_stats_text(team_name: str, stats: Optional[TeamAdvancedStatsDTO], season: Optional[str] = None) -> str:
    """Format team advanced and baseline performance metrics with preseason guard."""
    season = season or current_season()
    if stats is None or getattr(stats, "is_preseason_empty", False):
        from bot.presentation.grid_formatter import format_team_preseason_metrics_stub
        grid_block = format_team_preseason_metrics_stub(width=28)
        return (
            f"📊 <b>Статистика команды: {escape(str(team_name))}</b>\n"
            f"🏀 <i>Сезон NBA {escape(str(season))} (Предсезонка)</i>\n\n"
            f"<pre>\n{escape(str(grid_block))}\n</pre>\n\n"
            f"⏳ <i>Официальные расширенные рейтинги эффективности лиги "
            f"будут рассчитаны после старта регулярного чемпионата.</i>"
        )

    effective_season = getattr(stats, "season", None) or season
    net_prefix = "+" if (stats.net_rating or 0.0) > 0 else ""
    pace_rank = f" (#{stats.pace_rank})" if stats.pace_rank else ""
    ortg_rank = f" (#{stats.ortg_rank})" if stats.ortg_rank else ""
    drtg_rank = f" (#{stats.drtg_rank})" if stats.drtg_rank else ""

    lines = [
        f"📊 <b>Статистика команды: {escape(str(team_name))}</b> (Срез: Сезон {escape(str(effective_season))})",
        "",
        f"⚡️ <b>Темп игры (Pace):</b> <b>{escape(str(stats.pace))}</b> влад/48мин{escape(str(pace_rank))}",
        f"🎯 <b>Offensive Rating (ORTG):</b> <b>{escape(str(stats.ortg))}</b>{escape(str(ortg_rank))}",
        f"🛡 <b>Defensive Rating (DRTG):</b> <b>{escape(str(stats.drtg))}</b>{escape(str(drtg_rank))}",
        f"⚖️ <b>Net Rating:</b> <b>{escape(str(net_prefix))}{escape(str(stats.net_rating))}</b>",
        "",
        "🏀 <b>Результативность:</b>",
        f"• Забивают в среднем: <b>{escape(str(stats.pts_per_game))}</b> очков",
        f"• Пропускают в среднем: <b>{escape(str(stats.opp_pts_per_game))}</b> очков",
        "",
        "💡 <i>ORTG / DRTG — количество набранных / пропущенных очков в пересчете на 100 владений.</i>",
    ]
    return "\n".join(lines)


def format_standings_text(conference: str, standings: LeagueStandingsDTO) -> str:
    """Format conference standings into strict 28-character monospace table."""
    conf_key = conference.lower()
    teams_list = standings.east if conf_key == "east" else standings.west
    conf_ru = "Восточная" if conf_key == "east" else "Западная"

    if not teams_list:
        return (
            f"🏆 <b>Турнирная таблица NBA ({escape(str(conf_ru))} конференция)</b>\n\n"
            f"Турнирная таблица за сезон {escape(str(standings.season))} пока недоступна."
        )

    from bot.presentation.grid_formatter import format_standings_table
    standings_data = [
        {
            "rank": t.rank,
            "team": t.abbreviation[:3],
            "w_l": f"{t.wins}-{t.losses}",
            "win_pct": t.win_pct,
            "gb": str(t.games_back),
            "strk": t.streak,
        }
        for t in teams_list
    ]
    grid_str = format_standings_table(standings_data)

    lines = [
        f"🏆 <b>Турнирная таблица NBA ({escape(str(conf_ru))} конференция)</b>",
        "",
        f"<pre>{escape(str(grid_str))}</pre>",
        "",
        "💡 <i>GB — отставание, STRK — текущая победная/проигрышная серия. "
        "Срез L10 доступен в индивидуальной карточке команды.</i>",
    ]
    return "\n".join(lines)



# 1. Main Teams Hub Entry Points
@router.message(F.text == "🏀 Команды")
@router.message(Command("teams"))
async def cmd_teams_hub(message: Message) -> None:
    """Open the Teams Hub menu from reply button or /teams command."""
    text = (
        "🏀 <b>Хаб команд NBA</b>\n\n"
        "Выберите интересующую вас конференцию или перейдите к турнирной таблице регулярного сезона:"
    )
    await message.answer(text, reply_markup=get_teams_hub_kb())


@router.callback_query(TeamNavCallback.filter(F.action == "hub"))
@screen_request
async def callback_teams_hub(callback: CallbackQuery) -> None:
    """Return to the primary Teams Hub screen."""
    text = (
        "🏀 <b>Хаб команд NBA</b>\n\n"
        "Выберите интересующую вас конференцию или перейдите к турнирной таблице регулярного сезона:"
    )
    await safe_edit_content(callback, text=text, reply_markup=get_teams_hub_kb())


# 2. Conference Selection
@router.callback_query(TeamNavCallback.filter(F.action == "conf"))
@screen_request
async def callback_conference_teams(
    callback: CallbackQuery,
    callback_data: TeamNavCallback,
    team_repo: TeamRepository,
) -> None:
    """Display 3-per-row grid of 15 teams for selected conference."""
    conf = callback_data.conference or "East"
    conf_ru = "Восточная" if conf.lower() == "east" else "Западная"

    teams = await team_repo.get_by_conference(conf)
    if not teams:
        teams = await team_repo.get_all()
        teams = [t for t in teams if t.conference.lower() == conf.lower()]

    # Sort alphabetically by full_name or division
    teams = sorted(teams, key=lambda t: t.full_name)

    text = (
        f"🏀 <b>{escape(str(conf_ru))} конференция NBA</b>\n\n"
        f"Выберите команду из списка (всего 15 клубов):"
    )
    kb = get_conference_teams_kb(conference=conf, teams=teams)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 3. Team Card
@router.callback_query(TeamNavCallback.filter(F.action == "card"))
@screen_request
async def callback_team_card(
    callback: CallbackQuery,
    callback_data: TeamNavCallback,
    team_repo: TeamRepository,
    user_pref_repo: Optional[UserPreferenceRepository] = None,
) -> None:
    """Display primary team card with standing summary and actions."""
    team_id = callback_data.team_id

    team = await team_repo.get_by_id(team_id)
    if not team:
        await callback.message.answer("⚠️ Команда не найдена.")
        return

    # Default standing stats
    rank = 1
    wins = 0
    losses = 0
    streak = "N/A"
    l10 = "N/A"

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
        team_id=team_id,
    )
    photo_prefix, link_preview_options = build_zero_payload_preview(team_id, is_player=False)
    text = photo_prefix + text
    kb = get_team_card_kb(team_id=team_id, conference=team.conference, is_favorite=is_fav)
    await safe_edit_content(callback, text=text, reply_markup=kb, link_preview_options=link_preview_options)


@router.callback_query(TeamNavCallback.filter(F.action.in_({"fav_set", "fav_remove"})))
async def callback_toggle_favorite(
    callback: CallbackQuery,
    callback_data: TeamNavCallback,
    team_repo: TeamRepository,
    user_pref_repo: Optional[UserPreferenceRepository] = None,
) -> None:
    """Handle adding or removing a team from user favorites."""
    user_id = callback.from_user.id
    team_id = callback_data.team_id
    action = callback_data.action

    team = await team_repo.get_by_id(team_id)
    if not team:
        await callback.answer("⚠️ Команда не найдена.", show_alert=True)
        return

    if action == "fav_set":
        if user_pref_repo:
            await user_pref_repo.set_favorite_team(user_id, team_id)
        await callback.answer(f"⭐ {team.full_name} теперь ваш любимый клуб!", show_alert=True)
        is_fav = True
    else:
        if user_pref_repo:
            await user_pref_repo.remove_favorite_team(user_id)
        await callback.answer(f"❌ {team.full_name} удалена из избранного", show_alert=True)
        is_fav = False

    kb = get_team_card_kb(team_id=team_id, conference=team.conference, is_favorite=is_fav)
    if callback.message:
        try:
            await callback.message.edit_reply_markup(reply_markup=kb)
        except Exception:
            pass


# 4. Team Roster
@router.callback_query(TeamNavCallback.filter(F.action == "roster"))
@screen_request
async def callback_team_roster(
    callback: CallbackQuery,
    callback_data: TeamNavCallback,
    team_repo: TeamRepository,
) -> None:
    """Display active roster with buttons linking to player cards."""
    team_id = callback_data.team_id

    team = await team_repo.get_by_id(team_id)
    team_name = team.full_name if team else "Команда"
    conf = team.conference if team else callback_data.conference

    try:
        roster = await stats_provider.get_team_roster(team_id)
        players = roster.players
    except StatsServiceUnavailableError as exc:
        await show_error(callback, callback_data)
        return
    except Exception as exc:
        logger.error(f"Failed to fetch team roster: {exc}", exc_info=True)
        await show_error(callback, callback_data)
        return

    season_label = roster.season
    if not roster.data_available:
        await safe_edit_content(callback, text=f"👥 <b>Текущий состав: {escape(str(team_name))} ({escape(str(season_label))})</b>\nСостав пока недоступен.",
                                reply_markup=navigation(callback_data, retry=True))
        return
    page_size = 6
    total_players = len(players)
    total_pages = max(1, (total_players + page_size - 1) // page_size)
    curr_page = max(1, min(callback_data.page, total_pages))
    start_idx = (curr_page - 1) * page_size
    page_players = players[start_idx : start_idx + page_size]

    player_items = []
    for p in page_players:
        jersey = f"#{p.jersey_number} " if p.jersey_number and p.jersey_number != "N/A" else ""
        pos_str = f"({p.position})" if p.position and p.position != "N/A" else ""
        hw_parts = []
        if getattr(p, "height", None) and p.height != "N/A":
            hw_parts.append(p.height)
        if getattr(p, "weight", None) and p.weight != "N/A":
            hw_parts.append(format_weight(p.weight))
        hw_str = f" │ {' │ '.join(hw_parts)}" if hw_parts else ""
        player_items.append(f"• {escape(str(jersey))}<b>{escape(str(p.full_name))}</b> {escape(str(pos_str))}{escape(str(hw_str))}".rstrip())

    players_block = "\n".join(player_items) if player_items else "<i>Нет данных</i>"

    text = (
        f"👥 <b>Текущий состав: {escape(str(team_name))} ({escape(str(season_label))})</b>\n"
        + ("⚠️ Резервный снимок: свежие данные недоступны.\n" if roster.is_stale else "")
        +
        f"Всего игроков в заявке: <b>{escape(str(total_players))}</b> (Стр. {escape(str(curr_page))}/{escape(str(total_pages))})\n\n"
        f"{players_block}\n\n"
        + (f"Источник: NBA API · получено {roster.fetched_at:%d.%m.%Y %H:%M} UTC\n" if roster.fetched_at else "")
        + f"<i>Нажмите на игрока ниже, чтобы открыть его карточку:</i>"
    )
    kb = get_team_roster_kb(
        team_id=team_id,
        players=players,
        page=callback_data.page,
        conference=conf,
    )
    await safe_edit_content(callback, text=text, reply_markup=kb)


@router.callback_query(TeamNavCallback.filter(F.action == "season_players"))
@screen_request
async def callback_team_season_players(
    callback: CallbackQuery,
    callback_data: TeamNavCallback,
    team_repo: TeamRepository,
) -> None:
    """Display confirmed regular-season appearances, independent of the roster snapshot."""
    from bot.database.repositories.season_roster import SeasonRosterRepository
    from bot.database.session import get_session
    from bot.schemas.team import RosterPlayerDTO

    team_id = callback_data.team_id
    season = current_season()
    team = await team_repo.get_by_id(team_id)
    name = team.full_name if team else "Команда"
    conference = team.conference if team else callback_data.conference
    try:
        async with get_session() as session:
            repo = SeasonRosterRepository(session)
            appearances = await repo.get_appearances(team_id, season)
            positions = await repo.get_positions([row.player_id for row in appearances], team_id, season)
            excluded = await repo.has_excluded_appearances(team_id, season)
            multi_team = await repo.get_multi_team_player_ids(
                [row.player_id for row in appearances], season
            )
    except Exception as exc:
        logger.error("Failed to load season players %s/%s: %s", team_id, season, exc, exc_info=True)
        await show_error(callback, callback_data)
        return

    pages = max(1, (len(appearances) + 5) // 6)
    page = max(1, min(callback_data.page, pages))
    selected = appearances[(page - 1) * 6:page * 6]
    lines = [f"🏀 <b>Игроки сезона: {escape(str(name))} ({escape(str(season))})</b>",
             "Игроки, выходившие на площадку · регулярный сезон"]
    if not appearances:
        lines.append("Данные об участниках регулярного сезона пока недоступны.")
    else:
        if excluded or any(row.coverage_status != "complete" for row in appearances):
            lines.append("⚠️ Список может быть неполным.")
        lines.append("")
        for row in selected:
            mark = " ↔" if row.player_id in multi_team else ""
            lines.append(f"• <b>{escape(str(row.player_name))}</b>{escape(str(mark))} · {escape(str(positions.get(row.player_id, '—')))} · {escape(str(row.games_played))} игр")
        lines.append("\n↔ — несколько клубов, не обязательно обмен. Общ. — общая позиция.")
    players = [RosterPlayerDTO(player_id=row.player_id, full_name=row.player_name,
                position=positions.get(row.player_id, "—"))
               for row in appearances]
    kb = get_team_roster_kb(
        team_id=team_id, players=players, page=page,
        conference=conference, action="season_players",
    )
    await safe_edit_content(callback, text="\n".join(lines), reply_markup=kb)


# 5. Team Advanced Stats
@router.callback_query(TeamNavCallback.filter(F.action == "stats"))
@screen_request
async def callback_team_stats(
    callback: CallbackQuery,
    callback_data: TeamNavCallback,
    team_repo: TeamRepository,
) -> None:
    """Display team advanced and baseline performance metrics."""
    team_id = callback_data.team_id

    team = await team_repo.get_by_id(team_id)
    team_name = team.full_name if team else "Команда"
    conf = team.conference if team else callback_data.conference

    try:
        stats = await stats_provider.get_team_stats(team_id)
    except StatsServiceUnavailableError as exc:
        await show_error(callback, callback_data)
        return
    except Exception as exc:
        logger.error(f"Failed to fetch team stats: {exc}", exc_info=True)
        await show_error(callback, callback_data)
        return

    text = format_team_stats_text(team_name=team_name, stats=stats)
    kb = get_team_stats_kb(team_id=team_id, conference=conf)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 6. League Standings
@router.callback_query(TeamNavCallback.filter(F.action == "standings"))
@screen_request
async def callback_standings(
    callback: CallbackQuery,
    callback_data: TeamNavCallback,
) -> None:
    """Display conference standings table."""
    conf = callback_data.conference or "East"

    try:
        standings = await stats_provider.get_standings()
    except StatsServiceUnavailableError as exc:
        await show_error(callback, callback_data)
        return
    except Exception as exc:
        logger.error(f"Failed to fetch standings: {exc}", exc_info=True)
        await show_error(callback, callback_data)
        return

    text = format_standings_text(conference=conf, standings=standings)
    kb = get_standings_kb(active_conf=conf)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 6.1. League Team Ratings Leaderboard
@router.callback_query(TeamRatingsCallback.filter())
@screen_request
async def callback_team_ratings(
    callback: CallbackQuery,
    callback_data: TeamRatingsCallback,
) -> None:
    """Display offensive and defensive ratings leaderboards for NBA teams."""
    metric = callback_data.metric or "ortg"
    page = max(1, callback_data.page)
    season = callback_data.season

    try:
        ratings = await stats_provider.get_league_team_ratings(season=season)
    except StatsServiceUnavailableError as exc:
        if callback.message:
            await callback.message.answer("⚠️ Данные временно недоступны. Попробуйте позже.")
        return
    except Exception as exc:
        logger.error(f"Failed to fetch team ratings: {exc}", exc_info=True)
        if callback.message:
            await callback.message.answer("⚠️ Ошибка при загрузке рейтингов команд.")
        return

    # Check if empty / preseason
    if not ratings:
        stub_text = format_team_ratings_preseason_stub(metric=metric, season=season or current_season())
        pre_kb = get_team_ratings_preseason_kb(metric=metric)
        await safe_edit_content(callback, text=stub_text, reply_markup=pre_kb)
        return

    sync_time = getattr(stats_provider, "last_ratings_sync_time", None)
    is_fallback = getattr(stats_provider, "is_ratings_fallback", False)
    text = format_team_ratings_table(
        teams=ratings,
        metric=metric,
        page=page,
        per_page=10,
        sync_time=sync_time,
        is_fallback=is_fallback,
        season=season,
    )
    total_pages = max(1, (len(ratings) + 9) // 10)
    kb = get_team_ratings_kb(metric=metric, page=page, total_pages=total_pages, season=season)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 7. Main Menu Shortcut
@router.callback_query(TeamNavCallback.filter(F.action == "menu"))
@screen_request
async def callback_main_menu(
    callback: CallbackQuery,
    user_pref_repo: Optional[UserPreferenceRepository] = None,
    team_repo: Optional[TeamRepository] = None,
    session: Optional[AsyncSession] = None,
    state: Optional[FSMContext] = None,
) -> None:
    """Return to the global bot menu with favorite team button if configured."""
    if state:
        await state.clear()
    user_id = callback.from_user.id if callback.from_user else None
    reply_kb = await get_main_menu_kb_for_user(user_id=user_id, session=session)

    if callback.message:
        await callback.message.answer(
            "🏠 Главное меню NBA Stats Bot:",
            reply_markup=reply_kb,
        )


# 8. Favorite Team Shortcut
@router.message(F.text.startswith("⭐ Мой клуб"))
@router.message(Command("myteam"))
async def cmd_my_favorite_team(
    message: Message,
    team_repo: TeamRepository,
    user_pref_repo: Optional[UserPreferenceRepository] = None,
    session: Optional[AsyncSession] = None,
) -> None:
    """Display user's favorite team card directly."""
    user_id = message.from_user.id if message.from_user else 0
    pref = await user_pref_repo.get_user_preference(user_id) if user_pref_repo else None

    if not pref or not pref.favorite_team_id:
        reply_kb = await get_main_menu_kb_for_user(user_id=user_id, session=session)
        await message.answer(
            "⭐ <b>Любимый клуб не выбран</b>\n\n"
            "Чтобы закрепить любимую команду, откройте раздел <b>🏀 Команды</b>, "
            "выберите клуб и нажмите кнопку <i>«⭐ Сделать любимым клубом»</i>.",
            reply_markup=reply_kb,
        )
        return

    team = await team_repo.get_by_id(pref.favorite_team_id)
    if not team:
        await message.answer("⚠️ Не удалось найти информацию о команде.")
        return

    rank, wins, losses, streak, l10 = 1, 0, 0, "N/A", "N/A"
    try:
        standings = await stats_provider.get_standings()
        all_teams = standings.east + standings.west
        entry = next((e for e in all_teams if e.team_id == team.id), None)
        if entry:
            rank = entry.rank
            wins = entry.wins
            losses = entry.losses
            streak = entry.streak
            l10 = entry.l10
    except Exception as exc:
        logger.warning(f"Could not load standings for team {team.id}: {exc}")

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
        team_id=team.id,
    )
    photo_prefix, link_preview_options = build_zero_payload_preview(team.id, is_player=False)
    text = photo_prefix + text
    kb = get_team_card_kb(team_id=team.id, conference=team.conference, is_favorite=True)
    await message.answer(text, reply_markup=kb, link_preview_options=link_preview_options)


# Alias for cross-module router calls
cmd_favorite_team = cmd_my_favorite_team
