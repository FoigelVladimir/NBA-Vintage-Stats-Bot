"""Handlers for the Teams Hub, rosters, standings, and team statistics."""
import asyncio
import logging
from datetime import timedelta, timezone
from html import escape
from typing import Optional

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.repositories.season_roster import SeasonRosterRepository
from bot.database.repositories.team import TeamRepository
from bot.database.repositories.user_preference_repository import (
    UserPreferenceRepository,
)
from bot.filters import InlineMagicFilter
from bot.handlers.screen_request import edit as edit_screen
from bot.handlers.screen_request import navigation, screen_request, show_error
from bot.keyboards import (
    TEAM_EMOJIS,
    TeamNavCallback,
    TeamRatingsCallback,
    get_conference_teams_kb,
    get_main_menu_kb_for_user,
    get_standings_kb,
    get_team_card_kb,
    get_team_ratings_kb,
    get_team_ratings_preseason_kb,
    get_team_roster_kb,
    get_team_stats_kb,
    get_teams_hub_kb,
)
from bot.presentation.grid_formatter import (
    format_team_ratings_table,
    format_weight,
)
from bot.presentation.media_preview import (
    build_zero_payload_preview,
)
from bot.schemas.operations import current_season
from bot.schemas.team import LeagueStandingsDTO, TeamAdvancedStatsDTO
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.handler_services import HandlerServices

logger = logging.getLogger(__name__)

router = Router(name="team_router")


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
    rank: Optional[int] = None,
    wins: Optional[int] = None,
    losses: Optional[int] = None,
    streak: str = "N/A",
    l10: str = "N/A",
    team_id: Optional[int] = None,
) -> str:
    """Format team primary card view matching technical specifications."""
    from bot.analytics.rules.championships_history import get_team_championships
    from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry

    if team_id is None:
        team_id = FranchiseLineageRegistry.get_team_id_by_name(
            team_name
        ) or FranchiseLineageRegistry.get_team_id_by_name(abbreviation)

    rings = get_team_championships(team_id) if team_id else []
    if rings:
        champ_line = (
            f"🏆 Чемпион NBA · подтверждено в архиве ({len(rings)}): {', '.join(rings)}"
        )
    else:
        champ_line = "🏆 Чемпион NBA: —"

    emoji = TEAM_EMOJIS.get(abbreviation, "🏀")
    conf_ru = {"east": "Восточная", "west": "Западная"}.get(
        conference.lower(), "Нет данных: "
    )
    conf_prep = {"east": "Востоке", "west": "Западе"}.get(conference.lower(), "—")

    lines = [
        f"{emoji} <b>{team_name.upper()} ({abbreviation})</b>",
        champ_line,
        f"{conf_ru} конференция | {division + ' Division' if division else 'Дивизион: нет данных'}",
        "",
    ]
    if wins == 0 and losses == 0:
        lines.append("🏀 В регулярном сезоне команда ещё не сыграла матчей.")
    elif wins is None or losses is None:
        lines.append("ℹ️ Текущее положение команды пока недоступно.")
    else:
        lines.extend(
            [
                f"🏆 <b>Текущее положение:</b> #{rank if rank is not None else '—'} на {conf_prep} ({wins}-{losses})",
                f"🔥 <b>Серия:</b> {streak} | <b>Последние 10 матчей:</b> {l10}",
            ]
        )
    return "\n".join(lines)


def format_team_stats_text(
    team_name: str, stats: Optional[TeamAdvancedStatsDTO], season: Optional[str] = None
) -> str:
    """Format team advanced and baseline performance metrics with preseason guard."""
    from bot.schemas.operations import current_season

    season = season or current_season()
    if stats is None:
        return f"📊 <b>Статистика команды: {team_name} ({season})</b>\nНет данных для выбранного сезона."
    if getattr(stats, "is_preseason_empty", False) and season < current_season():
        from bot.analytics.metric_availability import historical_ratings_absence

        return (
            f"📊 <b>Статистика команды: {team_name} ({season})</b>\n"
            + historical_ratings_absence(season)
        )
    if getattr(stats, "is_preseason_empty", False):
        from bot.presentation.grid_formatter import format_team_preseason_metrics_stub

        grid_block = format_team_preseason_metrics_stub(width=28)
        return (
            f"📊 <b>Статистика команды: {team_name}</b>\n"
            f"🏀 <i>Сезон NBA {season} (Предсезонка)</i>\n\n"
            f"<pre>\n{grid_block}\n</pre>\n\n"
            f"⏳ <i>Официальные расширенные рейтинги эффективности лиги "
            f"будут рассчитаны после старта регулярного чемпионата.</i>"
        )

    effective_season = getattr(stats, "season", None) or season
    net_prefix = "+" if (stats.net_rating or 0.0) > 0 else ""
    pace_rank = f" (#{stats.pace_rank})" if stats.pace_rank else ""
    ortg_rank = f" (#{stats.ortg_rank})" if stats.ortg_rank else ""
    drtg_rank = f" (#{stats.drtg_rank})" if stats.drtg_rank else ""

    def known(value: Optional[float]) -> str:
        return "—" if value is None else str(value)

    lines = [
        f"📊 <b>Статистика команды: {team_name}</b> (Срез: Сезон {effective_season})",
        "",
        f"⚡️ <b>Темп игры (Pace):</b> <b>{known(stats.pace)}</b> влад/48мин{pace_rank}",
        f"🎯 <b>Offensive Rating (ORTG):</b> <b>{known(stats.ortg)}</b>{ortg_rank}",
        f"🛡 <b>Defensive Rating (DRTG):</b> <b>{known(stats.drtg)}</b>{drtg_rank}",
        f"⚖️ <b>Net Rating:</b> <b>{net_prefix}{known(stats.net_rating)}</b>",
        "",
        "🏀 <b>Результативность:</b>",
        f"• Забивают в среднем: <b>{known(stats.pts_per_game)}</b> очков",
        f"• Пропускают в среднем: <b>{known(stats.opp_pts_per_game)}</b> очков",
        "",
        "💡 <i>ORTG / DRTG — количество набранных / пропущенных очков в пересчете на 100 владений.</i>",
    ]
    if any(getattr(stats, field) is None for field in ('pace', 'ortg', 'drtg', 'net_rating', 'pts_per_game', 'opp_pts_per_game')):
        lines.append("— показатель не подтверждён доступными данными этого сезона.")
    return "\n".join(lines)


def format_standings_text(
    conference: str, standings: Optional[LeagueStandingsDTO]
) -> str:
    """Format conference standings into strict 28-character monospace table."""
    if standings is None:
        return "🏆 <b>Турнирная таблица NBA</b>\n\nНет данных."
    conf_key = conference.lower()
    teams_list = standings.east if conf_key == "east" else standings.west
    conf_ru = "Восточная" if conf_key == "east" else "Западная"

    if not teams_list:
        return (
            f"🏆 <b>Турнирная таблица NBA ({conf_ru} конференция)</b>\n\n"
            f"Турнирная таблица за сезон {standings.season} пока недоступна."
        )

    from bot.presentation.grid_formatter import format_standings_table

    standings_data = [
        {
            "rank": t.rank,
            "team": t.abbreviation[:3],
            "w_l": f"{t.wins}-{t.losses}"
            if t.wins is not None and t.losses is not None
            else "—",
            "win_pct": t.win_pct,
            "gb": str(t.games_back),
            "strk": t.streak,
        }
        for t in teams_list
    ]
    grid_str = format_standings_table(standings_data)

    lines = [
        f"🏆 <b>Турнирная таблица NBA ({conf_ru} конференция)</b>",
        "",
        f"<pre>{grid_str}</pre>",
        "",
        "💡 <i>GB — отставание, STRK — текущая победная/проигрышная серия. "
        "Срез L10 доступен в индивидуальной карточке команды.</i>",
    ]
    if any(t.rank is None for t in teams_list):
        lines.append("Место (#) не подтверждено источником; порядок строк не является официальным местом.")
    if standings.fetched_at:
        stamp = standings.fetched_at.astimezone(timezone(timedelta(hours=3))).strftime(
            "%d.%m.%Y %H:%M МСК"
        )
        lines.append(f"Данные на {stamp}")
    if not standings.results_available:
        lines.append(
            "ℹ️ Состав конференций подтверждён. Результаты текущего сезона ещё не подтверждены источником."
        )
    elif standings.is_stale:
        lines.append("⏳ Таблица требует обновления и может не учитывать последние матчи.")
    return "\n".join(lines)


# 1. Main Teams Hub Entry Points
@router.message(Command("leaders"))
async def cmd_league_leaders(message: Message, *, services: HandlerServices) -> None:
    try:
        leaders = await services.teams.get_league_leaders()
    except StatsServiceUnavailableError as exc:
        await message.answer(str(exc))
        return
    labels = {
        "PTS": "Очки",
        "REB": "Подборы",
        "AST": "Передачи",
        "FG_PCT": "Точность с игры",
        "FG3_PCT": "Трёхочковые",
    }
    lines = [
        f"🏀 <b>Лидеры NBA · {escape(leaders.season)}</b>",
        "Квалифицированные списки NBA, регулярный сезон.",
    ]
    for key, rows in leaders.categories.items():
        lines.append("\n<b>" + labels.get(key, escape(key)) + "</b>")
        for rank, row in enumerate(rows, 1):
            value = f"{row.value:.1%}" if key.endswith("PCT") else f"{row.value:.1f}"
            lines.append(f"{rank}. {escape(row.name)} — {value}")
        if not rows:
            lines.append(
                "Актуальный список участников не подтверждён."
                if leaders.is_stale
                else "Пока нет квалифицированных участников."
            )
    if leaders.is_stale:
        lines.append("\n⏳ Список устарел. Обновление источника пока не получено.")
    if leaders.fetched_at:
        stamp = leaders.fetched_at.astimezone(timezone(timedelta(hours=3))).strftime(
            "%d.%m.%Y %H:%M МСК"
        )
        lines.append(f"\nДанные на {stamp}")
    await message.answer("\n".join(lines))


@router.message(InlineMagicFilter(F.text == "🏀 Команды"))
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

    teams = (
        await team_repo.get_all()
        if conf == "All"
        else await team_repo.get_by_conference(conf)
    )
    teams = sorted(teams, key=lambda t: t.full_name)
    title = "Все команды" if conf == "All" else f"{conf_ru} конференция"
    text = f"🏀 <b>{title} NBA</b>\n\n"
    text += (
        f"Команд в базе: {len(teams)}. Выберите команду:"
        if teams
        else "Нет данных о составе конференции в новой базе."
    )
    kb = get_conference_teams_kb(conference=conf, teams=teams)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 3. Team Card
@router.callback_query(TeamNavCallback.filter(F.action == "payroll_rank"))
@screen_request
async def callback_payroll_rank(
    callback: CallbackQuery, callback_data: TeamNavCallback
):
    from decimal import Decimal

    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    from bot.services.finance import ranked_payrolls, read_finance, source_note

    ledger = await read_finance(current_season())
    ranked = ranked_payrolls(ledger) if ledger else []
    pages = max(1, (len(ranked) + 9) // 10)
    page = max(1, min(callback_data.page, pages))
    buttons = []
    text = f"💰 <b>Платежки · {current_season()}</b>\n"
    if ranked:
        lines = ["", " № Клуб   млн $  %пот APR", "────────────────────────"]
        for index, team in enumerate(
            ranked[(page - 1) * 10 : page * 10], (page - 1) * 10 + 1
        ):
            amount = Decimal(team.cap_salary) / Decimal(1_000_000)
            percent = Decimal(team.cap_salary) * 100 / ledger.thresholds.salary_cap
            badge = (
                "2"
                if team.apron_salary > ledger.thresholds.second_apron
                else "1"
                if team.apron_salary > ledger.thresholds.first_apron
                else "—"
            )
            lines.append(
                f"{index:2} {team.abbreviation:3} {amount:7.2f} {percent:5.1f} {badge:>3}"
            )
            buttons.append(
                [
                    InlineKeyboardButton(
                        text=f"{team.abbreviation} · платежка",
                        callback_data=TeamNavCallback(
                            action="payroll", team_id=team.team_id, page=page
                        ).pack(),
                    )
                ]
            )
        text += (
            "Сортировка по сумме для потолка зарплат.\n<pre>"
            + escape("\n".join(lines))
            + "</pre>\nмлн $ — сумма для потолка, включая права на свободных агентов (cap holds).\n%пот — доля потолка зарплат; больше 100% — выше потолка.\nAPR: — не выше первого порога, 1 — выше первого, 2 — выше второго. Apron — порог ограничений на сделки и состав. Он определяется по отдельной базе, поэтому высокая сумма в рейтинге не всегда означает превышение apron."
        )
        if len(ranked) < 30:
            text += f"\nПодтверждённая выборка: {len(ranked)}/30. Остальные команды пока без позиции."
        text += "\n" + source_note(ledger)
    else:
        text += "Данные для рейтинга и отметок apron пока не загружены."
    navigation_buttons = [
        InlineKeyboardButton(
            text=label,
            callback_data=TeamNavCallback(action="payroll_rank", page=target).pack(),
        )
        for target, label in ((page - 1, "◀️"), (page + 1, "▶️"))
        if 1 <= target <= pages
    ]
    if navigation_buttons:
        buttons.append(navigation_buttons)
    buttons.append(
        [
            InlineKeyboardButton(
                text="⬅️ Команды", callback_data=TeamNavCallback(action="hub").pack()
            )
        ]
    )
    await safe_edit_content(
        callback, text, InlineKeyboardMarkup(inline_keyboard=buttons)
    )


@router.callback_query(TeamNavCallback.filter(F.action == "payroll"))
@screen_request
async def callback_team_payroll(
    callback: CallbackQuery, callback_data: TeamNavCallback
):
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    from bot.services.finance import read_finance, team_finance_details

    ledger = await read_finance(current_season())
    team = (
        next((t for t in ledger.teams if t.team_id == callback_data.team_id), None)
        if ledger
        else None
    )
    buttons = []
    text = (
        team_finance_details(team, ledger)
        if team and ledger
        else "💰 Финансовые показатели пока не опубликованы."
    )
    buttons.append(
        [
            InlineKeyboardButton(
                text="⬅️ В карточку команды",
                callback_data=TeamNavCallback(
                    action="card",
                    team_id=callback_data.team_id,
                    conference=callback_data.conference,
                    origin_page=callback_data.page,
                ).pack(),
            ),
            InlineKeyboardButton(
                text="💰 Рейтинг",
                callback_data=TeamNavCallback(
                    action="payroll_rank", page=callback_data.page
                ).pack(),
            ),
        ]
    )
    await safe_edit_content(
        callback, text, InlineKeyboardMarkup(inline_keyboard=buttons)
    )


@router.callback_query(TeamNavCallback.filter(F.action.in_({"history", "historical"})))
async def callback_removed_team_history(callback: CallbackQuery):
    """Answer obsolete buttons without keeping the removed screen alive."""
    await callback.answer("Раздел истории команд отключён", show_alert=True)


@router.callback_query(TeamNavCallback.filter(F.action == "seasons"))
@screen_request
async def callback_team_seasons(
    callback: CallbackQuery, callback_data: TeamNavCallback, team_repo: TeamRepository
):
    years = await team_repo.get_seasons(callback_data.team_id)
    page = max(1, callback_data.page)
    selected = years[(page - 1) * 8 : page * 8]
    buttons = []
    for year in selected:
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"🏀 Игроки {year}",
                    callback_data=callback_data.model_copy(
                        update={
                            "action": "season_players",
                            "season": year,
                            "page": 1,
                            "origin_page": page,
                        }
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text=f"📊 {year}",
                    callback_data=callback_data.model_copy(
                        update={
                            "action": "stats",
                            "season": year,
                            "page": 1,
                            "origin_page": page,
                        }
                    ).pack(),
                ),
            ]
        )
    pages = []
    if page > 1:
        pages.append(
            InlineKeyboardButton(
                text="◀️",
                callback_data=callback_data.model_copy(
                    update={"page": page - 1}
                ).pack(),
            )
        )
    if page * 8 < len(years):
        pages.append(
            InlineKeyboardButton(
                text="▶️",
                callback_data=callback_data.model_copy(
                    update={"page": page + 1}
                ).pack(),
            )
        )
    if pages:
        buttons.append(pages)
    from bot.keyboards.team import get_team_section_back_kb

    buttons.extend(
        get_team_section_back_kb(
            callback_data.team_id, callback_data.conference
        ).inline_keyboard
    )
    await safe_edit_content(
        callback,
        text="📜 <b>Сезоны команды</b>\nВыберите статистику или участников сезона."
        if years
        else "📜 Нет архивных данных команды.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )


@router.callback_query(TeamNavCallback.filter(F.action == "card"))
@screen_request
async def callback_team_card(
    callback: CallbackQuery,
    callback_data: TeamNavCallback,
    team_repo: TeamRepository,
    user_pref_repo: Optional[UserPreferenceRepository] = None,
    *,
    services: HandlerServices,
) -> None:
    """Display primary team card with standing summary and actions."""
    team_id = callback_data.team_id

    team = await team_repo.get_by_id(team_id)
    if not team:
        await callback.message.answer("⚠️ Команда не найдена.")
        return

    # Default standing stats
    try:
        metadata = await services.teams.get_team_metadata(team_id)
        conference, division = metadata.conference, metadata.division
    except StatsServiceUnavailableError:
        conference, division = team.conference, team.division
    rank = None
    wins = None
    losses = None
    streak = "N/A"
    l10 = "N/A"

    try:
        standings = await services.teams.get_standings()
        if standings is None or standings.season != current_season():
            raise LookupError("Current standings not saved")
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

    text = await asyncio.to_thread(
        format_team_card_text,
        team_name=team.full_name,
        abbreviation=team.abbreviation,
        conference=conference,
        division=division,
        rank=rank,
        wins=wins,
        losses=losses,
        streak=streak,
        l10=l10,
        team_id=team_id,
    )
    from bot.services.finance import team_finance_card_block

    text += await team_finance_card_block(team_id)
    photo_prefix, link_preview_options = build_zero_payload_preview(
        team_id, is_player=False
    )
    text = photo_prefix + text
    kb = get_team_card_kb(
        team_id=team_id,
        conference=team.conference,
        is_favorite=is_fav,
        origin_page=callback_data.origin_page,
    )
    await safe_edit_content(
        callback, text=text, reply_markup=kb, link_preview_options=link_preview_options
    )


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

    # Capture scalar display values before a write can expire the read ORM object.
    team_name, conference = team.full_name, team.conference
    if user_pref_repo is None:
        await callback.answer(
            "Не удалось сохранить избранное. Попробуйте позже.", show_alert=True
        )
        return
    is_fav = action == "fav_set"
    try:
        if is_fav:
            await user_pref_repo.set_favorite_team(user_id, team_id)
        else:
            await user_pref_repo.remove_favorite_team(user_id)
    except Exception as error:
        logging.getLogger(__name__).warning(
            "Favorite write failed: %s", type(error).__name__
        )
        await callback.answer(
            "Не удалось сохранить избранное. Попробуйте позже.", show_alert=True
        )
        return
    await callback.answer(
        f"⭐ {team_name}: команда добавлена в избранное"
        if is_fav
        else f"Команда {team_name} удалена из избранного",
        show_alert=True,
    )
    kb = get_team_card_kb(
        team_id=team_id,
        conference=conference,
        is_favorite=is_fav,
        origin_page=callback_data.origin_page,
    )
    if callback.message:
        try:
            await callback.message.edit_reply_markup(reply_markup=kb)
        except TelegramBadRequest as error:
            if "message is not modified" not in str(error).lower():
                logging.getLogger(__name__).warning(
                    "Favorite keyboard update failed: %s", type(error).__name__
                )


# 4. Team Roster
@router.callback_query(TeamNavCallback.filter(F.action == "roster"))
@screen_request
async def callback_team_roster(
    callback: CallbackQuery,
    callback_data: TeamNavCallback,
    team_repo: TeamRepository,
    *,
    services: HandlerServices,
) -> None:
    """Display active roster with buttons linking to player cards."""
    team_id = callback_data.team_id

    team = await team_repo.get_by_id(team_id)
    team_name = team.full_name if team else "Команда"
    conf = team.conference if team else callback_data.conference

    try:
        roster = await services.teams.get_team_roster(team_id)
        players = roster.players if roster else []
    except StatsServiceUnavailableError:
        await show_error(callback, callback_data)
        return
    except Exception as exc:
        logger.error(f"Failed to fetch team roster: {exc}", exc_info=True)
        await show_error(callback, callback_data)
        return

    if roster is None:
        await safe_edit_content(
            callback,
            text=f"👥 <b>Состав: {team_name}</b>\nНет данных.",
            reply_markup=navigation(callback_data, retry=True),
        )
        return
    season_label = roster.season
    if not roster.data_available:
        await safe_edit_content(
            callback,
            text=f"👥 <b>Текущий состав: {team_name} ({season_label})</b>\nСостав пока недоступен.",
            reply_markup=navigation(callback_data, retry=True),
        )
        return
    page_size = 6
    total_players = len(players)
    total_pages = max(1, (total_players + page_size - 1) // page_size)
    curr_page = max(1, min(callback_data.page, total_pages))
    start_idx = (curr_page - 1) * page_size
    page_players = players[start_idx : start_idx + page_size]

    player_items = []
    for p in page_players:
        jersey = (
            f"#{p.jersey_number} "
            if p.jersey_number and p.jersey_number != "N/A"
            else ""
        )
        pos_str = f"({p.position})" if p.position and p.position != "N/A" else ""
        hw_parts = []
        if getattr(p, "height", None) and p.height != "N/A":
            hw_parts.append(p.height)
        if getattr(p, "weight", None) and p.weight != "N/A":
            hw_parts.append(format_weight(p.weight))
        hw_str = f" │ {' │ '.join(hw_parts)}" if hw_parts else ""
        player_items.append(
            f"• {jersey}<b>{p.full_name}</b> {pos_str}{hw_str}".rstrip()
        )

    players_block = "\n".join(player_items) if player_items else "<i>Нет данных</i>"

    text = (
        f"👥 <b>Текущий состав: {team_name} ({season_label})</b>\n"
        + f"Всего игроков в заявке: <b>{total_players}</b> (Стр. {curr_page}/{total_pages})\n\n"
        f"{players_block}\n\n"
        + (
            f"Получено {roster.fetched_at.astimezone(timezone(timedelta(hours=3))):%d.%m.%Y %H:%M МСК}\n"
            if roster.fetched_at
            else ""
        )
        + "<i>Нажмите на игрока ниже, чтобы открыть его карточку:</i>"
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
    season_roster_repo: SeasonRosterRepository,
) -> None:
    """Display confirmed regular-season appearances, independent of the roster snapshot."""
    from bot.schemas.team import RosterPlayerDTO

    team_id = callback_data.team_id
    from bot.schemas.operations import current_season

    season = callback_data.season or current_season()
    team = await team_repo.get_by_id(team_id)
    name = team.full_name if team else "Команда"
    conference = team.conference if team else callback_data.conference
    try:
        appearances = await season_roster_repo.get_appearances(team_id, season)
        player_ids = [row.player_id for row in appearances]
        positions = await season_roster_repo.get_positions(player_ids, team_id, season)
        jerseys = await season_roster_repo.get_jerseys(player_ids, team_id, season)
        excluded = await season_roster_repo.has_excluded_appearances(team_id, season)
        multi_team = await season_roster_repo.get_multi_team_player_ids(
            player_ids, season
        )
        clubs = await season_roster_repo.get_season_clubs(player_ids, season)
    except Exception as exc:
        logger.error(
            "Failed to load season players %s/%s: %s",
            team_id,
            season,
            exc,
            exc_info=True,
        )
        await show_error(callback, callback_data)
        return

    pages = max(1, (len(appearances) + 5) // 6)
    page = max(1, min(callback_data.page, pages))
    selected = appearances[(page - 1) * 6 : page * 6]
    lines = [
        f"🏀 <b>Игроки сезона: {name} ({season})</b>",
        "Игроки, выходившие на площадку · регулярный сезон",
    ]
    if not appearances:
        lines.append("Данные об участниках регулярного сезона пока недоступны.")
    else:
        if excluded:
            lines.append(
                "⚠️ Не удалось открыть карточки части участников исходного списка."
            )
        lines.append("")
        for row in selected:
            mark = " ↔" if row.player_id in multi_team else ""
            jersey = f" #{jerseys[row.player_id]}" if row.player_id in jerseys else ""
            lines.append(
                f"• <b>{row.player_name}</b>{jersey}{mark} · {positions.get(row.player_id, '—')} · {row.games_played} игр"
            )
            if mark:
                lines.append(
                    "  Клубы сезона: " + ", ".join(clubs.get(row.player_id, []))
                )
        lines.append("\n↔ — несколько клубов, не обязательно обмен.")
    players = [
        RosterPlayerDTO(
            player_id=row.player_id,
            full_name=row.player_name,
            position=positions.get(row.player_id, "—"),
            jersey_number=jerseys.get(row.player_id, "N/A"),
        )
        for row in appearances
    ]
    kb = get_team_roster_kb(
        team_id=team_id,
        players=players,
        page=page,
        conference=conference,
        action="season_players",
        season=season,
        origin_page=callback_data.origin_page,
    )
    await safe_edit_content(callback, text="\n".join(lines), reply_markup=kb)


# 5. Team Advanced Stats
@router.callback_query(TeamNavCallback.filter(F.action == "stats"))
@screen_request
async def callback_team_stats(
    callback: CallbackQuery,
    callback_data: TeamNavCallback,
    team_repo: TeamRepository,
    *,
    services: HandlerServices,
) -> None:
    """Display team advanced and baseline performance metrics."""
    team_id = callback_data.team_id

    team = await team_repo.get_by_id(team_id)
    team_name = team.full_name if team else "Команда"
    conf = team.conference if team else callback_data.conference

    try:
        stats = (
            await services.teams.get_team_stats(team_id, season=callback_data.season)
            if callback_data.season
            else await services.teams.get_team_stats(team_id)
        )
    except StatsServiceUnavailableError:
        await show_error(callback, callback_data)
        return
    except Exception as exc:
        logger.error(f"Failed to fetch team stats: {exc}", exc_info=True)
        await show_error(callback, callback_data)
        return

    from bot.schemas.operations import current_season

    text = format_team_stats_text(
        team_name=team_name,
        stats=stats,
        season=callback_data.season or current_season(),
    )
    kb = get_team_stats_kb(
        team_id=team_id,
        conference=conf,
        season=callback_data.season,
        origin_page=callback_data.origin_page,
    )
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 6. League Standings
@router.callback_query(TeamNavCallback.filter(F.action == "standings"))
@screen_request
async def callback_standings(
    callback: CallbackQuery,
    callback_data: TeamNavCallback,
    *,
    services: HandlerServices,
) -> None:
    """Display conference standings table."""
    conf = callback_data.conference or "East"

    try:
        standings = await services.teams.get_standings()
    except StatsServiceUnavailableError:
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
    *,
    services: HandlerServices,
    session: Optional[AsyncSession] = None,
) -> None:
    """Display offensive and defensive ratings leaderboards for NBA teams."""
    metric = callback_data.metric or "ortg"
    page = max(1, callback_data.page)
    season = callback_data.season

    try:
        ratings = await services.teams.get_league_team_ratings(season=season)
    except StatsServiceUnavailableError as exc:
        if callback.message:
            await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to fetch team ratings: {exc}", exc_info=True)
        if callback.message:
            await callback.message.answer("⚠️ Ошибка при загрузке рейтингов команд.")
        return

    # Check if empty / preseason
    if not ratings:
        from bot.schemas.operations import current_season

        stub_text = f"📊 <b>Рейтинги команд ({season or current_season()})</b>\nНет данных для выбранного сезона."
        from bot.database.repositories.team_ratings_repository import (
            TeamRatingsRepository,
        )
        previous = await TeamRatingsRepository(session).latest_before(season or current_season()) if session else None
        pre_kb = get_team_ratings_preseason_kb(metric=metric, previous=previous)
        await safe_edit_content(callback, text=stub_text, reply_markup=pre_kb)
        return

    sync_time = getattr(services.stats, "last_ratings_sync_time", None)
    is_fallback = getattr(services.stats, "is_ratings_fallback", False)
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
    kb = get_team_ratings_kb(
        metric=metric, page=page, total_pages=total_pages, season=season
    )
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
@router.message(InlineMagicFilter(F.text.startswith("⭐ Мой клуб")))
@router.message(Command("myteam"))
async def cmd_my_favorite_team(
    message: Message,
    team_repo: TeamRepository,
    user_pref_repo: Optional[UserPreferenceRepository] = None,
    session: Optional[AsyncSession] = None,
    *,
    services: HandlerServices,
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

    rank, wins, losses, streak, l10 = None, None, None, "N/A", "N/A"
    try:
        standings = await services.teams.get_standings()
        if standings is None or standings.season != current_season():
            raise LookupError("Current standings not saved")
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

    text = await asyncio.to_thread(
        format_team_card_text,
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
    from bot.services.finance import team_finance_card_block

    text += await team_finance_card_block(team.id)
    photo_prefix, link_preview_options = build_zero_payload_preview(
        team.id, is_player=False
    )
    text = photo_prefix + text
    kb = get_team_card_kb(team_id=team.id, conference=team.conference, is_favorite=True)
    await message.answer(
        text, reply_markup=kb, link_preview_options=link_preview_options
    )


# Alias for cross-module router calls
cmd_favorite_team = cmd_my_favorite_team
