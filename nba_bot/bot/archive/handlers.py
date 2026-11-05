"""Handlers for the Historical Seasons Archive Hub, All-NBA teams, and All-Star games."""
from aiogram import Router

from bot.filters import InlineMagicFilter
import asyncio
import logging
from typing import Optional, Union

from aiogram import F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.analytics.rules.all_defensive_history import get_all_defensive_team
from bot.analytics.rules.all_rookie_history import get_all_rookie_team
from bot.analytics.rules.awards_history import get_season_awards
from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
from bot.database.repositories.archive import ArchiveRepository
from bot.database.repositories.season_roster import SeasonRosterRepository
from bot.keyboards import (
    ArchiveDefensiveCallback,
    ArchiveDraftCallback,
    ArchiveNavCallback,
    ArchivePlayoffsCallback,
    ArchiveRatingsCallback,
    ArchiveRookieCallback,
    ArchiveRosterCallback,
    ArchiveStandingsCallback,
    get_all_defensive_kb,
    get_all_nba_kb,
    get_all_rookie_kb,
    get_all_star_kb,
    get_archive_draft_kb,
    get_archive_playoffs_kb,
    get_archive_ratings_kb,
    get_archive_roster_kb,
    get_archive_standings_kb,
    get_decade_seasons_kb,
    get_decades_kb,
    get_season_card_kb,
)
from bot.presentation.grid_formatter import (
    format_all_star_summary_view,
    format_draft_page,
    format_playoffs_summary_view,
    format_standings_grid,
    format_team_ratings_table,
)
from bot.schemas.archive import (
    AllNBATeamDTO,
    SeasonAwardsDTO,
    SeasonDraftDTO,
)
from bot.schemas.operations import current_season
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.handler_services import HandlerServices

logger = logging.getLogger(__name__)

router = Router(name="archive_router")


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

    if (start_year is not None and start_year >= int(current_season()[:4])) or (
        champion_name and ("TBD" in champion_name or finals_score == "TBD")
    ):
        lines = [
            f"🏆 <b>ИТОГИ СЕЗОНА NBA {season_id}</b>",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            f"🏀 Сезон NBA {season_id} находится в процессе (предсезонка). Итоговые награды, чемпион и сетка плей-офф будут сформированы по завершении чемпионата.",
        ]
        return "\n".join(lines)

    lines = [
        f"🏆 <b>ИТОГИ СЕЗОНА NBA {season_id}</b>",
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
        f"🥇 <b>Чемпион:</b> {champion_name or 'Нет данных'}",
        f"🥈 <b>Финалист:</b> {runner_up_name or 'Нет данных'}",
        f"⚔️ <b>Счет финальной серии:</b> {finals_score or 'Нет данных'}",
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
        if awards.all_star_mvp:
            lines.append(f"⭐ <b>MVP Матча звёзд:</b> {awards.all_star_mvp}")
        if awards.sixth_man:
            lines.append(f"⚡️ <b>6th Man:</b> {awards.sixth_man}")
        if awards.mip:
            lines.append(f"📈 <b>MIP:</b> {awards.mip}")
        if awards.clutch_poy:
            lines.append(f"❄️ <b>Clutch POY:</b> {awards.clutch_poy}")
        if awards.coty:
            lines.append(f"👔 <b>Тренер года:</b> {awards.coty}")
        if awards.scoring_leader:
            lines.append(
                f"🎯 <b>Лидер по очкам:</b> {awards.scoring_leader}"
                + (
                    f" — {awards.scoring_ppg:.1f} PPG"
                    if awards.scoring_ppg is not None
                    else ""
                )
            )
    else:
        if season_mvp and season_mvp != "Не вручался":
            lines.append(f"👑 <b>MVP регулярного сезона:</b> {season_mvp}")
        if finals_mvp and finals_mvp != "Не вручался":
            lines.append(f"🎖 <b>MVP Финала:</b> {finals_mvp}")
        if scoring_leader and scoring_leader != "N/A":
            lines.append(f"🎯 <b>Лидер по очкам:</b> {scoring_leader}")

    return "\n".join(lines)


# 1. Main Archive Entry Points
@router.message(InlineMagicFilter(F.text.in_({"📦 Архив сезонов", "📜 Архив сезонов"})))
@router.message(Command("archive"))
async def cmd_archive_menu(message: Message) -> None:
    """Open the Historical Archive decades selector."""
    text = (
        "📦 <b>Архив исторических сезонов NBA (1946–2026)</b>\n\n"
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
        "📦 <b>Архив исторических сезонов NBA (1946–2026)</b>\n\n"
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
    _decade = callback_data.decade or "1990s"

    season = await archive_repo.get_season(season_id)
    if not season:
        await callback.message.answer(f"⚠️ Сезон {season_id} не найден в архиве.")
        return

    champ_id = season.champion_team_id or await asyncio.to_thread(
        FranchiseLineageRegistry.get_team_id_by_name, season.champion_name
    )
    runner_id = await asyncio.to_thread(
        FranchiseLineageRegistry.get_team_id_by_name, season.runner_up_name
    )

    text = await asyncio.to_thread(
        format_season_card_text,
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
    season_roster_repo: SeasonRosterRepository,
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
        from bot.schemas.team import RosterPlayerDTO

        appearances = await season_roster_repo.get_appearances(team_id, season_id)
        player_ids = [row.player_id for row in appearances]
        positions = await season_roster_repo.get_positions(
            player_ids, team_id, season_id
        )
        jerseys = await season_roster_repo.get_jerseys(player_ids, team_id, season_id)
        excluded = await season_roster_repo.has_excluded_appearances(team_id, season_id)
        multi_team = await season_roster_repo.get_multi_team_player_ids(
            player_ids, season_id
        )
        clubs = await season_roster_repo.get_season_clubs(player_ids, season_id)
    except Exception as exc:
        logger.error(
            f"Failed to load season players for {team_id} ({season_id}): {exc}",
            exc_info=True,
        )
        await callback.message.answer("⚠️ Ошибка при загрузке игроков сезона.")
        return

    if appearances and identity.team_name == "Нет данных":
        identity = identity.model_copy(
            update={
                "team_name": appearances[0].team_name,
                "abbreviation": appearances[0].team_tri,
            }
        )
    team_badge = (
        "🟢"
        if identity.abbreviation == "SEA"
        else ("🔴" if identity.abbreviation == "CHI" else "🏀")
    )

    lines = [
        f"{team_badge} <b>{identity.team_name} ({identity.abbreviation})</b>",
        f"📅 <b>Игроки сезона {season_id}</b>",
        "Игроки, выходившие на площадку · регулярный сезон",
        "",
    ]
    if not appearances:
        lines.append("Данные об игроках этого сезона пока недоступны.")
    else:
        current_page = max(1, min(page, (len(appearances) + 7) // 8))
        selected = appearances[(current_page - 1) * 8 : current_page * 8]
        lines.append(
            f"👥 Подтверждено игроков: <b>{len(appearances)}</b> · стр. {current_page}"
        )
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

    text = "\n".join(lines)
    player_links = [
        RosterPlayerDTO(
            player_id=row.player_id,
            full_name=row.player_name,
            position=positions.get(row.player_id, "—"),
            jersey_number=jerseys.get(row.player_id, "N/A"),
        )
        for row in appearances
    ]
    kb = get_archive_roster_kb(
        team_id=team_id,
        season_id=season_id,
        players=player_links,
        decade=decade,
        page=page,
    )
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 4. All-NBA Teams
@router.callback_query(ArchiveNavCallback.filter(F.action == "all_nba"))
async def callback_archive_all_nba(
    callback: CallbackQuery,
    callback_data: ArchiveNavCallback,
    *,
    services: HandlerServices,
) -> None:
    """Display All-NBA 1st and 2nd teams with clickable player profiles."""
    await callback.answer()
    season_id = callback_data.season_id or "1995-96"
    decade = callback_data.decade or "1990s"

    try:
        start_year = (
            int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
        )
    except Exception:
        start_year = 2000

    if start_year >= int(current_season()[:4]):
        await callback.answer(
            f"⏳ Сезон {season_id} ещё продолжается. Плей-офф и символические сборные будут сформированы по окончании чемпионата.",
            show_alert=True,
        )
        return

    try:
        teams = await services.archive.get_historical_all_nba(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(
            f"Failed to load All-NBA teams for {season_id}: {exc}", exc_info=True
        )
        await callback.message.answer(
            "⚠️ Ошибка при загрузке символических сборных All-NBA."
        )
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
            "ℹ️ В новой базе нет записей символических сборных для этого сезона.",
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
            lines.append(
                f"• <b>{p.full_name}</b> ({p.position}, {p.team_abbreviation})"
            )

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
    *,
    services: HandlerServices,
) -> None:
    """Display All-Rookie 1st team with clickable player profiles."""
    await callback.answer()
    season_id = getattr(callback_data, "season_id", None) or "1995-96"
    decade = getattr(callback_data, "decade", None) or "1990s"

    try:
        start_year = (
            int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
        )
    except Exception:
        start_year = 2000

    if start_year >= int(current_season()[:4]):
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
        rookie_team = await services.archive.get_all_rookie_team(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(
            f"Failed to load All-Rookie team for {season_id}: {exc}", exc_info=True
        )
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
    if rookie_team.second_team:
        lines.append("\n<b>🥈 2-я сборная новичков:</b>")
        for p in rookie_team.second_team:
            lines.append(
                f"• <b>{p.full_name}</b> ({p.position}, {p.team_abbreviation})"
            )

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
    *,
    services: HandlerServices,
) -> None:
    """Display All-Defensive 1st and 2nd teams with clickable player profiles."""
    await callback.answer()
    season_id = getattr(callback_data, "season_id", None) or "1995-96"
    decade = getattr(callback_data, "decade", None) or "1990s"

    try:
        start_year = (
            int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
        )
    except Exception:
        start_year = 2000

    if start_year >= int(current_season()[:4]):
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
        def_team = await services.archive.get_all_defensive_team(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(
            f"Failed to load All-Defensive team for {season_id}: {exc}", exc_info=True
        )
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
    *,
    services: HandlerServices,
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
    if start_year is not None and start_year >= int(current_season()[:4]):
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
        summary = await services.archive.get_all_star_game_summary(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(
            f"Failed to load All-Star summary for {season_id}: {exc}", exc_info=True
        )
        await callback.message.answer("⚠️ Ошибка при загрузке данных Матча Звезд.")
        return

    text = format_all_star_summary_view(summary, season_id)
    kb = get_all_star_kb(season_id=season_id, decade=decade, summary=summary)
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 6. Historical Standings View
@router.callback_query(ArchiveStandingsCallback.filter())
@router.callback_query(ArchiveNavCallback.filter(F.action == "standings"))
async def callback_archive_standings(
    callback: CallbackQuery,
    callback_data: Union[ArchiveStandingsCallback, ArchiveNavCallback],
    *,
    services: HandlerServices,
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
        standings = await services.teams.get_standings(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(
            f"Failed to load historical standings for {season_id}: {exc}", exc_info=True
        )
        await callback.message.answer("⚠️ Ошибка при загрузке турнирной таблицы сезона.")
        return

    if standings is None:
        await safe_edit_content(
            callback,
            text=f"📊 <b>Таблица сезона {season_id}</b>\n\nТаблица этого сезона пока недоступна.",
            reply_markup=get_archive_standings_kb(
                season_id, conf="East", decade=decade, east_count=0, west_count=0
            ),
        )
        return

    # If default conference, prefer champion's conference, fallback to East
    if conf == "default":
        conf = "East"
        try:
            summary = await services.archive.get_playoffs_summary(season_id)
            if summary and summary.champion:
                c_name = summary.champion.lower()
                if any(
                    c_name in t.team_name.lower() or t.abbreviation.lower() in c_name
                    for t in standings.west
                ):
                    conf = "West"
        except Exception:
            pass

    east_count = len(standings.east)
    west_count = len(standings.west)

    groups = {
        "East": standings.east,
        "West": standings.west,
        "Central": standings.central,
        "Unknown": standings.unclassified,
    }
    if not groups.get(conf):
        conf = next((key for key, group in groups.items() if group), "East")
    raw_teams = groups[conf]
    conf_title = {
        "East": "Восток",
        "West": "Запад",
        "Central": "Центр",
        "Unknown": "Группа не подтверждена источником",
    }[conf]
    if int(season_id[:4]) >= 1970 and conf in ("East", "West"):
        conf_title = (
            "Восточная конференция" if conf == "East" else "Западная конференция"
        )
    conf_badge = "📋"
    # Source ranks remain unknown when only wins/losses establish display order.
    sorted_teams = sorted(
        raw_teams,
        key=lambda x: (
            x.rank if x.rank is not None else 999,
            -(x.win_pct if x.win_pct is not None else -1),
            x.team_name,
        ),
    )
    conf_teams = sorted_teams

    lines = [
        f"📊 <b>ТУРНИРНАЯ ТАБЛИЦА РЕГУЛЯРКИ ({season_id})</b>",
        f"{conf_badge} <b>{conf_title} · {len(conf_teams)} команд:</b>\n",
    ]
    if conf_teams:
        lines.append(f"<pre>{format_standings_grid(conf_teams)}</pre>")
    else:
        lines.append("<i>В архиве нет таблицы для выбранной группы.</i>")
    if not standings.results_available:
        lines.append(
            "ℹ️ Состав конференций подтверждён. Результаты текущего сезона ещё не подтверждены источником."
        )

    text = "\n".join(lines)
    kb = get_archive_standings_kb(
        season_id=season_id,
        conf=conf,
        decade=decade,
        east_count=east_count,
        west_count=west_count,
        central_count=len(standings.central),
        unknown_count=len(standings.unclassified),
    )
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 7. Historical Playoffs Bracket View
@router.callback_query(ArchivePlayoffsCallback.filter())
@router.callback_query(ArchiveNavCallback.filter(F.action == "playoffs"))
async def callback_archive_playoffs(
    callback: CallbackQuery,
    callback_data: Union[ArchivePlayoffsCallback, ArchiveNavCallback],
    *,
    services: HandlerServices,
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
        start_year = (
            int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
        )
    except Exception:
        start_year = 2000

    if start_year >= int(current_season()[:4]):
        await callback.answer(
            f"⏳ Сезон {season_id} ещё продолжается. Плей-офф и символические сборные будут сформированы по окончании чемпионата.",
            show_alert=True,
        )
        return

    try:
        summary = await services.archive.get_playoffs_summary(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(
            f"Failed to load playoffs summary for {season_id}: {exc}", exc_info=True
        )
        await callback.message.answer("⚠️ Ошибка при загрузке сетки плей-офф.")
        return

    text = format_playoffs_summary_view(summary, round_filter=round_filter)
    kb = get_archive_playoffs_kb(
        season_id=season_id,
        current_round=round_filter,
        decade=decade,
        all_season_series=summary.series if summary else None,
        has_group_games=bool(summary and summary.group_games),
    )
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 8. Historical NBA Draft View
@router.callback_query(ArchiveDraftCallback.filter())
async def callback_archive_draft(
    callback: CallbackQuery,
    callback_data: ArchiveDraftCallback,
    *,
    services: HandlerServices,
) -> None:
    """Display NBA Draft selections for historical season with round toggle and pagination."""
    await callback.answer()
    season_id = callback_data.season_id or "2024-25"
    round_num = callback_data.round_num if callback_data.round_num is not None else 1
    page = callback_data.page or 1
    decade = callback_data.decade or "2020s"

    try:
        start_year = (
            int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
        )
    except Exception:
        start_year = 2024

    try:
        draft = await services.archive.get_draft_history(season_id)
    except StatsServiceUnavailableError as exc:
        await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to load draft for {season_id}: {exc}", exc_info=True)
        await callback.message.answer("⚠️ Ошибка при загрузке драфта.")
        return

    if draft is None:
        draft = SeasonDraftDTO(season=season_id, draft_year=start_year, picks=[])
    text = format_draft_page(draft, round_num=round_num, page=page)
    kb = get_archive_draft_kb(
        season_id=season_id,
        draft=draft,
        round_num=round_num,
        page=page,
        decade=decade,
    )
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 8.1. Historical Season Team Ratings Leaderboard
@router.callback_query(ArchiveRatingsCallback.filter())
async def callback_archive_ratings(
    callback: CallbackQuery,
    callback_data: ArchiveRatingsCallback,
    *,
    services: HandlerServices,
) -> None:
    """Display offensive and defensive ratings leaderboards for a historical season."""
    await callback.answer()
    season_id = callback_data.season_id
    metric = callback_data.metric or "ortg"
    page = max(1, callback_data.page)
    decade = callback_data.decade

    try:
        ratings = await services.teams.get_league_team_ratings(season=season_id)
    except StatsServiceUnavailableError as exc:
        if callback.message:
            await callback.message.answer(f"⚠️ {exc.user_friendly_message}")
        return
    except Exception as exc:
        logger.error(f"Failed to load ratings for {season_id}: {exc}", exc_info=True)
        if callback.message:
            await callback.message.answer("⚠️ Ошибка при загрузке рейтингов команд.")
        return

    text = format_team_ratings_table(
        teams=ratings,
        metric=metric,
        page=page,
        per_page=10,
        season=season_id,
    )
    total_pages = max(1, (len(ratings) + 9) // 10) if ratings else 1
    kb = get_archive_ratings_kb(
        season_id=season_id,
        decade=decade,
        metric=metric,
        page=page,
        total_pages=total_pages,
    )
    await safe_edit_content(callback, text=text, reply_markup=kb)


# 9. Global Main Menu Return
@router.callback_query(InlineMagicFilter(F.data.in_(["arch_main_menu", "nav:main_menu", "main_menu"]),
                                       callback_prefixes=(), callback_exact=('arch_main_menu', 'nav:main_menu', 'main_menu')))
async def callback_arch_global_menu(
    callback: CallbackQuery,
    state: Optional[FSMContext] = None,
    session: Optional[AsyncSession] = None,
) -> None:
    """Return to the global bot menu from archive hub."""
    await callback.answer()
    if state:
        await state.clear()
    user_id = callback.from_user.id if callback.from_user else None
    from bot.keyboards.common import get_main_menu_kb_for_user

    reply_kb = await get_main_menu_kb_for_user(user_id=user_id, session=session)
    if callback.message:
        await callback.message.answer(
            "🏠 Главное меню NBA Stats Bot:",
            reply_markup=reply_kb,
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
callback_archive_ratings_view = callback_archive_ratings
