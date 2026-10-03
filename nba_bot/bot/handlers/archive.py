"""Handlers for the Historical Seasons Archive Hub, All-NBA teams, and All-Star games."""
import logging
from typing import Optional, Union

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.analytics.rules.all_defensive_history import get_all_defensive_team
from bot.analytics.rules.all_rookie_history import get_all_rookie_team
from bot.analytics.rules.awards_history import get_season_awards
from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
from bot.database.repositories.archive import ArchiveRepository
from bot.keyboards import (
    ArchiveDefensiveCallback,
    ArchiveDraftCallback,
    ArchiveNavCallback,
    ArchivePlayoffsCallback,
    ArchiveRookieCallback,
    ArchiveRosterCallback,
    ArchiveStandingsCallback,
    get_all_defensive_kb,
    get_all_nba_kb,
    get_all_rookie_kb,
    get_all_star_kb,
    get_archive_draft_kb,
    get_archive_playoffs_kb,
    get_archive_roster_kb,
    get_archive_standings_kb,
    get_decade_seasons_kb,
    get_decades_kb,
    get_main_keyboard,
    get_season_card_kb,
)
from bot.presentation.grid_formatter import (
    format_draft_page,
    format_playoffs_summary_view,
    format_standings_grid,
)
from bot.schemas.archive import (
    AllDefensiveTeamDTO,
    AllNBATeamDTO,
    AllRookieTeamDTO,
    AllStarGameFormat,
    AllStarGameSummaryDTO,
    SeasonAwardsDTO,
)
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
    awards: Optional[SeasonAwardsDTO] = None,
) -> str:
    """Format primary historical season card matching technical specifications."""
    start_year = None
    try:
        start_year = int(season_id.split("-")[0])
    except Exception:
        pass

    if (start_year is not None and start_year >= 2026) or (champion_name and ("TBD" in champion_name or finals_score == "TBD")):
        lines = [
            f"🏆 <b>ИТОГИ СЕЗОНА NBA {season_id}</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            f"🏀 Сезон NBA {season_id} находится в процессе (предсезонка). Итоговые награды, чемпион и сетка плей-офф будут сформированы по завершении чемпионата.",
        ]
        return "\n".join(lines)

    lines = [
        f"🏆 <b>ИТОГИ СЕЗОНА NBA {season_id}</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"🥇 <b>Чемпион:</b> {champion_name}",
        f"🥈 <b>Финалист:</b> {runner_up_name}",
        f"⚔️ <b>Счет финальной серии:</b> {finals_score}",
        "",
    ]

    if awards is None:
        awards = get_season_awards(season_id)

    if awards is not None:
        if awards.mvp:
            lines.append(f"👑 <b>MVP регулярного сезона:</b> {awards.mvp}")
        if awards.finals_mvp:
            lines.append(f"🎖 <b>MVP Финала:</b> {awards.finals_mvp}")
        if awards.dpoy:
            lines.append(f"🛡 <b>DPOY:</b> {awards.dpoy}")
        if awards.roty:
            lines.append(f"🌟 <b>ROTY:</b> {awards.roty}")
        if awards.sixth_man:
            lines.append(f"⚡️ <b>6th Man:</b> {awards.sixth_man}")
        if awards.mip:
            lines.append(f"📈 <b>MIP:</b> {awards.mip}")
        if awards.clutch_poy:
            lines.append(f"❄️ <b>Clutch POY:</b> {awards.clutch_poy}")
        if awards.coty:
            lines.append(f"👔 <b>Тренер года:</b> {awards.coty}")
        if awards.scoring_leader:
            lines.append(f"🎯 <b>Лидер по очкам:</b> {awards.scoring_leader}")
    else:
        if season_mvp and season_mvp != "Не вручался":
            lines.append(f"👑 <b>MVP регулярного сезона:</b> {season_mvp}")
        if finals_mvp and finals_mvp != "Не вручался":
            lines.append(f"🎖 <b>MVP Финала:</b> {finals_mvp}")
        if scoring_leader and scoring_leader != "N/A":
            lines.append(f"🎯 <b>Лидер по очкам:</b> {scoring_leader}")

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

    champ_id = FranchiseLineageRegistry.get_team_id_by_name(season.champion_name)
    runner_id = FranchiseLineageRegistry.get_team_id_by_name(season.runner_up_name)

    text = format_season_card_text(
        season_id=season.season_id,
        champion_name=season.champion_name,
        runner_up_name=season.runner_up_name,
        finals_score=season.finals_score,
        finals_mvp=season.finals_mvp,
        season_mvp=season.season_mvp,
        scoring_leader=season.scoring_leader,
    )
    kb = get_season_card_kb(
        season_id=season.season_id,
        decade=season.decade,
        champ_team_id=champ_id,
        champ_name=season.champion_name,
        runner_up_team_id=runner_id,
        runner_up_name=season.runner_up_name,
    )
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 3.1 Historical Team Roster
@router.callback_query(ArchiveRosterCallback.filter())
async def callback_archive_roster(
    callback: CallbackQuery,
    callback_data: ArchiveRosterCallback,
) -> None:
    """Display historical team roster for a specific season with clickable player profiles."""
    await callback.answer()
    team_id = callback_data.team_id
    season_id = callback_data.season_id
    decade = callback_data.decade or "1990s"
    page = callback_data.page

    # Resolve era-specific identity (e.g. Seattle SuperSonics instead of OKC)
    identity = FranchiseLineageRegistry.get_team_identity(team_id, season_id)

    try:
        roster = await stats_provider.get_team_roster(team_id=team_id, season=season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to load historical roster for {team_id} ({season_id}): {exc}", exc_info=True)
        await callback.message.answer("⚠️ Ошибка при загрузке исторического состава команды.")
        return

    team_badge = "🟢" if identity.abbreviation == "SEA" else ("🔴" if identity.abbreviation == "CHI" else "🏀")

    lines = [
        f"{team_badge} <b>{identity.team_name} ({identity.abbreviation})</b>",
        f"📅 <b>Исторический состав — Сезон {season_id}</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"👥 Всего игроков в ростере: <b>{len(roster.players)}</b>\n",
    ]

    for p in roster.players:
        num_str = f"#{p.jersey} " if p.jersey else ""
        pos_str = f"({p.position})" if p.position else ""
        hw_parts = []
        if p.height:
            hw_parts.append(p.height)
        if p.weight:
            hw_parts.append(f"{p.weight} lbs")
        hw_str = f" | {', '.join(hw_parts)}" if hw_parts else ""
        lines.append(f"• {num_str}<b>{p.full_name}</b> {pos_str}{hw_str}")

    lines.append("\n<i>Нажмите на игрока ниже, чтобы открыть его карточку:</i>")
    text = "\n".join(lines)
    kb = get_archive_roster_kb(
        team_id=team_id,
        season_id=season_id,
        players=roster.players,
        decade=decade,
        page=page,
    )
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
        start_year = int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
    except Exception:
        start_year = 2000

    if start_year >= 2026:
        await callback.answer(
            f"⏳ Сезон {season_id} ещё продолжается. Плей-офф и символические сборные будут сформированы по окончании чемпионата.",
            show_alert=True,
        )
        return

    try:
        teams = await stats_provider.get_historical_all_nba(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to load All-NBA teams for {season_id}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Ошибка при загрузке символических сборных All-NBA.")
        return

    # Strictly filter out any mock dummy players like "All-NBA Guard 1"
    valid_teams: list[AllNBATeamDTO] = []
    total_valid_players = 0
    for team in teams:
        real_players = [p for p in team.players if "all-nba" not in p.full_name.lower()]
        if real_players:
            valid_teams.append(team.model_copy(update={"players": real_players}))
            total_valid_players += len(real_players)

    if total_valid_players == 0:
        lines = [
            f"🎖 <b>Символические сборные All-NBA ({season_id})</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n",
            "ℹ️ Составы символических сборных для данного сезона находятся в обработке.",
        ]
        text = "\n".join(lines)
        kb = get_all_nba_kb(season_id=season_id, teams=[], decade=decade)
        await safe_edit_content(callback, text=text, reply_markup=kb)
        return

    lines = [
        f"🎖 <b>Символические сборные All-NBA ({season_id})</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
    ]
    for team in valid_teams:
        if team.team_number == 1:
            team_title = "🥇 1-я сборная All-NBA:"
        elif team.team_number == 2:
            team_title = "🥈 2-я сборная All-NBA:"
        else:
            team_title = "🥉 3-я сборная All-NBA:"
        lines.append(f"\n<b>{team_title}</b>")
        for p in team.players:
            lines.append(f"• <b>{p.full_name}</b> ({p.position}, {p.team_abbreviation})")

    lines.append("\n<i>Нажмите на игрока ниже, чтобы открыть его карточку:</i>")
    text = "\n".join(lines)
    kb = get_all_nba_kb(season_id=season_id, teams=valid_teams, decade=decade)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 4.1 All-Rookie 1st Team
@router.callback_query(ArchiveRookieCallback.filter())
@router.callback_query(ArchiveNavCallback.filter(F.action == "all_rookie"))
async def callback_archive_all_rookie(
    callback: CallbackQuery,
    callback_data: Union[ArchiveRookieCallback, ArchiveNavCallback],
) -> None:
    """Display All-Rookie 1st team with clickable player profiles."""
    await callback.answer()
    season_id = getattr(callback_data, "season_id", None) or "1995-96"
    decade = getattr(callback_data, "decade", None) or "1990s"

    try:
        start_year = int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
    except Exception:
        start_year = 2000

    if start_year >= 2026:
        await callback.answer(
            f"⏳ Сезон {season_id} ещё продолжается. Плей-офф и символические сборные будут сформированы по окончании чемпионата.",
            show_alert=True,
        )
        return

    if start_year < 1962:
        lines = [
            f"👶 <b>1-я Сборная новичков NBA ({season_id})</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "ℹ️ Сборная новичков NBA не вручалась до сезона 1962–63.",
        ]
        text = "\n".join(lines)
        kb = get_all_rookie_kb(season_id=season_id, rookie_team=None, decade=decade)
        await safe_edit_content(callback, text=text, reply_markup=kb)
        return

    try:
        rookie_team = await stats_provider.get_all_rookie_team(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to load All-Rookie team for {season_id}: {exc}", exc_info=True)
        rookie_team = get_all_rookie_team(season_id)

    if not rookie_team or not rookie_team.players:
        lines = [
            f"👶 <b>1-я Сборная новичков NBA ({season_id})</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "ℹ️ Сборная новичков NBA не вручалась до сезона 1962–63.",
        ]
        text = "\n".join(lines)
        kb = get_all_rookie_kb(season_id=season_id, rookie_team=None, decade=decade)
        await safe_edit_content(callback, text=text, reply_markup=kb)
        return

    lines = [
        f"👶 <b>1-я Сборная новичков NBA ({season_id})</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "<b>🥇 1-я сборная новичков:</b>",
    ]
    for p in rookie_team.players:
        tm = getattr(p, "team_abbreviation", None) or getattr(p, "team_name", "")
        team_str = f", {tm}" if tm else ""
        lines.append(f"• <b>{p.full_name}</b> ({p.position}{team_str})")

    lines.append("\n<i>Нажмите на игрока ниже, чтобы открыть его карточку:</i>")
    text = "\n".join(lines)
    kb = get_all_rookie_kb(season_id=season_id, rookie_team=rookie_team, decade=decade)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 4.2 All-Defensive Teams
@router.callback_query(ArchiveDefensiveCallback.filter())
@router.callback_query(ArchiveNavCallback.filter(F.action == "all_defensive"))
async def callback_archive_all_defensive(
    callback: CallbackQuery,
    callback_data: Union[ArchiveDefensiveCallback, ArchiveNavCallback],
) -> None:
    """Display All-Defensive 1st and 2nd teams with clickable player profiles."""
    await callback.answer()
    season_id = getattr(callback_data, "season_id", None) or "1995-96"
    decade = getattr(callback_data, "decade", None) or "1990s"

    try:
        start_year = int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
    except Exception:
        start_year = 2000

    if start_year >= 2026:
        await callback.answer(
            f"⏳ Сезон {season_id} ещё продолжается. Плей-офф и символические сборные будут сформированы по окончании чемпионата.",
            show_alert=True,
        )
        return

    if start_year < 1968:
        lines = [
            f"🛡 <b>Сборные лучших защитников NBA ({season_id})</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "ℹ️ Сборные лучших защитников NBA не вручались до сезона 1968–69.",
        ]
        text = "\n".join(lines)
        kb = get_all_defensive_kb(season_id=season_id, def_team=None, decade=decade)
        await safe_edit_content(callback, text=text, reply_markup=kb)
        return

    try:
        def_team = await stats_provider.get_all_defensive_team(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to load All-Defensive team for {season_id}: {exc}", exc_info=True)
        def_team = get_all_defensive_team(season_id)

    if not def_team or (not def_team.first_team and not def_team.second_team):
        lines = [
            f"🛡 <b>Сборные лучших защитников NBA ({season_id})</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "ℹ️ Сборные лучших защитников NBA не вручались до сезона 1968–69.",
        ]
        text = "\n".join(lines)
        kb = get_all_defensive_kb(season_id=season_id, def_team=None, decade=decade)
        await safe_edit_content(callback, text=text, reply_markup=kb)
        return

    lines = [
        f"🛡 <b>Сборные лучших защитников NBA ({season_id})</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        "<b>🥇 1-я сборная All-Defensive:</b>",
    ]
    for p in def_team.first_team:
        tm = getattr(p, "team_abbreviation", None) or getattr(p, "team_name", "")
        team_str = f", {tm}" if tm else ""
        lines.append(f"• <b>{p.full_name}</b> ({p.position}{team_str})")

    lines.append("\n<b>🥈 2-я сборная All-Defensive:</b>")
    for p in def_team.second_team:
        tm = getattr(p, "team_abbreviation", None) or getattr(p, "team_name", "")
        team_str = f", {tm}" if tm else ""
        lines.append(f"• <b>{p.full_name}</b> ({p.position}{team_str})")

    lines.append("\n<i>Нажмите на игрока ниже, чтобы открыть его карточку:</i>")
    text = "\n".join(lines)
    kb = get_all_defensive_kb(season_id=season_id, def_team=def_team, decade=decade)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 5. All-Star Game Summary
@router.callback_query(ArchiveNavCallback.filter(F.action == "all_star"))
async def callback_archive_all_star(
    callback: CallbackQuery,
    callback_data: ArchiveNavCallback,
) -> None:
    """Display All-Star Game summary, score, and rosters with polymorphic formats."""
    await callback.answer()
    season_id = callback_data.season_id or "1995-96"
    decade = callback_data.decade or "1990s"

    # Pre-1951 seasons check: the first All-Star Game in NBA history was held on March 2, 1951 (season 1950-51)
    start_year = None
    try:
        start_year = int(season_id.split("-")[0])
    except Exception:
        pass

    if start_year is not None and start_year < 1950:
        lines = [
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "ℹ️ <b>Исторический регламент NBA:</b>",
            "ℹ️ Матч Всех Звёзд не проводился: первый в истории All-Star Game состоялся в сезоне 1950–51 (2 марта 1951 г., Бостон).",
        ]
        text = "\n".join(lines)
        kb = get_all_star_kb(season_id=season_id, decade=decade, summary=None)
        await safe_edit_content(callback, text=text, reply_markup=kb)
        return

    # Active / future season check: ASG not yet held (2026-27 and later)
    if start_year is not None and start_year >= 2026:
        lines = [
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            f"⏳ Матч Всех Звёзд сезона {season_id} ещё не состоялся. Составы будут объявлены лигой.",
        ]
        text = "\n".join(lines)
        kb = get_all_star_kb(season_id=season_id, decade=decade, summary=None)
        await safe_edit_content(callback, text=text, reply_markup=kb)
        return

    # 1998-99 NBA Lockout season check: All-Star Game in Philadelphia was officially cancelled
    if season_id == "1998-99":
        lines = [
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "ℹ️ <b>Исторический регламент NBA:</b>",
            "⚠️ Матч Всех Звёзд сезона 1998–99 был отменен ассоциацией из-за локаута НБА.",
        ]
        text = "\n".join(lines)
        kb = get_all_star_kb(season_id=season_id, decade=decade, summary=None)
        await safe_edit_content(callback, text=text, reply_markup=kb)
        return

    try:
        summary = await stats_provider.get_all_star_game_summary(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to load All-Star summary for {season_id}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Ошибка при загрузке данных Матча Звезд.")
        return

    if getattr(summary, "status", "") == "asg_upcoming":
        lines = [
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            f"⏳ Матч Всех Звёзд сезона {season_id} ещё не состоялся. Составы будут объявлены лигой.",
        ]
        text = "\n".join(lines)
        kb = get_all_star_kb(season_id=season_id, decade=decade, summary=None)
        await safe_edit_content(callback, text=text, reply_markup=kb)
        return

    if getattr(summary, "status", "") == "asg_not_established":
        lines = [
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "ℹ️ <b>Исторический регламент NBA:</b>",
            "ℹ️ Матч Всех Звёзд не проводился: первый в истории All-Star Game состоялся в сезоне 1950–51 (2 марта 1951 г., Бостон).",
        ]
        text = "\n".join(lines)
        kb = get_all_star_kb(season_id=season_id, decade=decade, summary=None)
        await safe_edit_content(callback, text=text, reply_markup=kb)
        return

    if getattr(summary, "status", "") == "asg_cancelled_lockout" or summary.mvp_name == "None (Lockout)":
        lines = [
            f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            "ℹ️ <b>Исторический регламент NBA:</b>",
            "⚠️ Матч Всех Звёзд сезона 1998–99 был отменен ассоциацией из-за локаута НБА.",
        ]
        text = "\n".join(lines)
        kb = get_all_star_kb(season_id=season_id, decade=decade, summary=None)
        await safe_edit_content(callback, text=text, reply_markup=kb)
        return

    format_label = {
        AllStarGameFormat.EAST_VS_WEST: "Классический формат (Восток vs Запад)",
        AllStarGameFormat.CAPTAINS_DRAFT: "Драфт капитанов (Captains Draft / Elam Ending)",
        AllStarGameFormat.TOURNAMENT_4_TEAMS: "Мини-турнир 4 команд (Semifinals + Final)",
    }.get(summary.format_type, "All-Star Game")
    if season_id == "2025-26":
        format_label = "Круговой турнир 3 команд (Round-Robin) + Финал 2 лучших"

    lines = [
        f"⭐ <b>Матч Всех Звезд NBA (All-Star Game {season_id})</b>",
        f"📋 <b>Формат:</b> {format_label}",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"🏀 <b>Итоговый счет:</b>",
        f"<b>{summary.team_1_name}</b> {summary.team_1_score} : {summary.team_2_score} <b>{summary.team_2_name}</b>",
        "",
        f"🏆 <b>MVP Матча Звезд:</b> {summary.mvp_name}",
    ]

    if getattr(summary, "tournament_bracket", None):
        lines.append(f"\n🏀 <b>Сетка турнира:</b>\n{summary.tournament_bracket}")

    if getattr(summary, "contest_winners", None):
        lines.append(f"\n🏆 <b>Победители конкурсов:</b>\n{summary.contest_winners}")

    if summary.rosters:
        for conf_or_team_name, roster in summary.rosters.items():
            lines.append(f"\n🌟 <b>Состав {conf_or_team_name}:</b>")
            if hasattr(roster, "starters") and (roster.starters or roster.reserves):
                if roster.starters:
                    title = "⭐️ <b>Стартовая пятерка:</b>" if roster.reserves else "⭐️ <b>Состав:</b>"
                    lines.append(title)
                    for p in roster.starters:
                        pos_str = f" ({p.position})" if p.position else ""
                        pts_str = f" — {p.pts} PTS" if (p.pts is not None and p.pts > 0) else ""
                        lines.append(f"• <b>{p.full_name}</b>{pos_str}{pts_str}")
                if roster.reserves:
                    lines.append("🔄 <b>Резервисты:</b>")
                    for p in roster.reserves:
                        pos_str = f" ({p.position})" if p.position else ""
                        pts_str = f" — {p.pts} PTS" if (p.pts is not None and p.pts > 0) else ""
                        lines.append(f"• <b>{p.full_name}</b>{pos_str}{pts_str}")
                if getattr(roster, "injury_replacements", None):
                    lines.append("🚑 <b>Замена по травме:</b>")
                    for p in roster.injury_replacements:
                        pos_str = f" ({p.position})" if p.position else ""
                        pts_str = f" — {p.pts} PTS" if (p.pts is not None and p.pts > 0) else ""
                        lines.append(f"• <b>{p.full_name}</b>{pos_str}{pts_str}")
                if getattr(roster, "injury_notes", None):
                    lines.append(f"ℹ️ <i>{roster.injury_notes}</i>")
            elif isinstance(roster, list):
                for p in roster:
                    lines.append(f"• {p.full_name} ({getattr(p, 'team_name', '')})")
    else:
        lines.append("\nℹ️ <i>Детальный протокол игроков матча находится в обработке.</i>")

    if getattr(summary, "injury_notes", None):
        lines.append(f"\n🩹 <b>Примечания о травмах:</b>\n{summary.injury_notes}")

    if summary.box_score:
        lines.append("\n📊 <b>Протокол матча (Box Score):</b>")
        for p in summary.box_score:
            three_pt_str = f" | {p.fg3m} 3PM" if (p.fg3m and p.fg3m > 0) else ""
            lines.append(f"• <b>{p.full_name}</b> ({p.team_name}): {p.pts} PTS • {p.reb} REB • {p.ast} AST{three_pt_str}")

    text = "\n".join(lines)
    kb = get_all_star_kb(season_id=season_id, decade=decade, summary=summary)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 6. Historical Standings View
@router.callback_query(ArchiveStandingsCallback.filter())
@router.callback_query(ArchiveNavCallback.filter(F.action == "standings"))
async def callback_archive_standings(
    callback: CallbackQuery,
    callback_data: Union[ArchiveStandingsCallback, ArchiveNavCallback],
) -> None:
    """Display regular season standings for historical season with conference pagination."""
    await callback.answer()
    if isinstance(callback_data, ArchiveStandingsCallback):
        season_id = callback_data.season_id or "1995-96"
        conf = callback_data.conf or "default"
        decade = callback_data.decade or "1990s"
    else:
        season_id = callback_data.season_id or "1995-96"
        conf = "default"
        decade = callback_data.decade or "1990s"

    try:
        standings = await stats_provider.get_standings(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to load historical standings for {season_id}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Ошибка при загрузке турнирной таблицы сезона.")
        return

    # If default conference, prefer champion's conference, fallback to East
    if conf == "default":
        conf = "East"
        try:
            summary = await stats_provider.get_playoffs_summary(season_id)
            if summary and summary.champion:
                c_name = summary.champion.lower()
                if any(c_name in t.team_name.lower() or t.abbreviation.lower() in c_name for t in standings.west):
                    conf = "West"
        except Exception:
            pass

    if conf == "West":
        conf_teams = standings.west
        conf_title = "Западная конференция"
        conf_badge = "🔸"
    else:
        conf = "East"
        conf_teams = standings.east
        conf_title = "Восточная конференция"
        conf_badge = "🔹"

    lines = [
        f"📊 <b>ТУРНИРНАЯ ТАБЛИЦА РЕГУЛЯРКИ ({season_id})</b>",
        f"{conf_badge} <b>{conf_title} (1–{len(conf_teams)}):</b>\n",
    ]
    if conf_teams:
        lines.append(f"<pre>{format_standings_grid(conf_teams)}</pre>")
    else:
        lines.append("<i>Турнирная таблица для выбранной конференции формируется.</i>")

    text = "\n".join(lines)
    kb = get_archive_standings_kb(season_id=season_id, conf=conf, decade=decade)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 7. Historical Playoffs Bracket View
@router.callback_query(ArchivePlayoffsCallback.filter())
@router.callback_query(ArchiveNavCallback.filter(F.action == "playoffs"))
async def callback_archive_playoffs(
    callback: CallbackQuery,
    callback_data: Union[ArchivePlayoffsCallback, ArchiveNavCallback],
) -> None:
    """Display playoffs series bracket for historical season with round navigation."""
    await callback.answer()
    if isinstance(callback_data, ArchivePlayoffsCallback):
        season_id = callback_data.season_id or "1995-96"
        round_filter = callback_data.round_filter or "finals"
        decade = callback_data.decade or "1990s"
    else:
        season_id = callback_data.season_id or "1995-96"
        round_filter = "finals"
        decade = callback_data.decade or "1990s"

    try:
        start_year = int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
    except Exception:
        start_year = 2000

    if start_year >= 2026:
        await callback.answer(
            f"⏳ Сезон {season_id} ещё продолжается. Плей-офф и символические сборные будут сформированы по окончании чемпионата.",
            show_alert=True,
        )
        return

    try:
        summary = await stats_provider.get_playoffs_summary(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to load playoffs summary for {season_id}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Ошибка при загрузке сетки плей-офф.")
        return

    text = format_playoffs_summary_view(summary, round_filter=round_filter)
    kb = get_archive_playoffs_kb(season_id=season_id, round_filter=round_filter, decade=decade)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 8. Historical NBA Draft View
@router.callback_query(ArchiveDraftCallback.filter())
async def callback_archive_draft(
    callback: CallbackQuery,
    callback_data: ArchiveDraftCallback,
) -> None:
    """Display NBA Draft selections for historical season with round toggle and pagination."""
    await callback.answer()
    season_id = callback_data.season_id or "2024-25"
    round_num = callback_data.round_num or 1
    page = callback_data.page or 1
    decade = callback_data.decade or "2020s"

    try:
        start_year = int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
    except Exception:
        start_year = 2024

    if start_year >= 2026:
        await callback.answer(
            f"⏳ Драфт {season_id} еще не состоялся.",
            show_alert=True,
        )
        return

    try:
        draft = await stats_provider.get_draft_history(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to load draft for {season_id}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Ошибка при загрузке драфта.")
        return

    text = format_draft_page(draft, round_num=round_num, page=page)
    kb = get_archive_draft_kb(
        season_id=season_id,
        draft=draft,
        round_num=round_num,
        page=page,
        decade=decade,
    )
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 9. Global Main Menu Return
@router.callback_query(F.data.in_(["arch_main_menu", "nav:main_menu", "main_menu"]))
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
callback_archive_roster_view = callback_archive_roster
callback_archive_standings_view = callback_archive_standings
callback_archive_playoffs_view = callback_archive_playoffs
callback_archive_draft_view = callback_archive_draft
callback_archive_global_menu = callback_arch_global_menu
callback_archive_rookie_view = callback_archive_all_rookie
callback_archive_defensive_view = callback_archive_all_defensive



