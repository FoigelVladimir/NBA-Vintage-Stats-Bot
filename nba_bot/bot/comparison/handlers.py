"""Handler router for Head-to-Head player comparison flow and FSM state machine."""
from sqlalchemy.ext.asyncio import AsyncSession

from aiogram import Router

from bot.filters import InlineMagicFilter
import asyncio
import logging
from typing import Optional

from aiogram import F
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from bot.database.repositories.player import PlayerRepository
from bot.players.keyboards import PlayerNavCallback
from bot.comparison.keyboards import (
    CompareNavCallback,
    get_compare_cancel_kb,
    get_compare_candidates_kb,
    get_compare_mode_kb,
    get_compare_screen_kb,
)
from bot.presentation.grid_formatter import (
    format_head_to_head_screen,
)
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.handler_services import HandlerServices

logger = logging.getLogger(__name__)

router = Router(name="compare_router")


class ComparisonState(StatesGroup):
    """FSM states for interactive Head-to-Head player comparison."""

    waiting_for_second_player = State()


class CompareSeasonCallback(CallbackData, prefix="cmps"):
    p1: int
    p2: int
    step: int
    first: int = 0
    year: int = 0
    page: int = 0


async def show_compare_seasons(message, selection, *, services: HandlerServices):
    player_id = selection.p1 if selection.step == 1 else selection.p2
    seasons = await services.players.get_seasons_list(player_id)
    periods = sorted({r.season_id for r in seasons}, reverse=True)
    if not periods:
        await message.edit_text(
            "В архиве нет сезонов для выбранного игрока.",
            reply_markup=get_compare_mode_kb(selection.p1, selection.p2),
        )
        return
    page = max(0, min(selection.page, (len(periods) - 1) // 12))
    buttons = [
        InlineKeyboardButton(
            text=period,
            callback_data=selection.model_copy(
                update={"year": int(period[:4]), "page": page}
            ).pack(),
        )
        for period in periods[page * 12 : (page + 1) * 12]
    ]
    keyboard = [buttons[i : i + 3] for i in range(0, len(buttons), 3)]
    paging = []
    for label, target in [("◀️", page - 1), ("▶️", page + 1)]:
        if 0 <= target <= (len(periods) - 1) // 12:
            paging.append(
                InlineKeyboardButton(
                    text=label,
                    callback_data=selection.model_copy(
                        update={"year": 0, "page": target}
                    ).pack(),
                )
            )
    if paging:
        keyboard.append(paging)
    keyboard.append(
        [
            InlineKeyboardButton(
                text="⬅️ Выбор режима",
                callback_data=CompareNavCallback(
                    action="modes", p1=selection.p1, p2=selection.p2
                ).pack(),
            )
        ]
    )
    await message.edit_text(
        f"📅 Выберите сезон {'первого' if selection.step == 1 else 'второго'} игрока:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
    )


@router.callback_query(CompareSeasonCallback.filter())
async def handle_compare_season_selection(
    callback: CallbackQuery,
    callback_data: CompareSeasonCallback,
    *,
    services: HandlerServices,
):
    if callback_data.step not in (1, 2) or not callback.message:
        await callback.answer("Некорректный выбор сезона.", show_alert=True)
        return
    if not callback_data.year:
        await callback.answer()
        await show_compare_seasons(callback.message, callback_data, services=services)
        return
    player_id = callback_data.p1 if callback_data.step == 1 else callback_data.p2
    seasons = await services.players.get_seasons_list(player_id)
    period = f"{callback_data.year}-{(callback_data.year + 1) % 100:02d}"
    if period not in {row.season_id for row in seasons}:
        await callback.answer(
            "Этот сезон отсутствует в архиве игрока.", show_alert=True
        )
        return
    await callback.answer()
    if callback_data.step == 1:
        await show_compare_seasons(
            callback.message,
            callback_data.model_copy(
                update={"step": 2, "first": callback_data.year, "year": 0, "page": 0}
            ),
            services=services,
        )
    else:
        first = f"{callback_data.first}-{(callback_data.first + 1) % 100:02d}"
        first_seasons = await services.players.get_seasons_list(callback_data.p1)
        if first not in {row.season_id for row in first_seasons}:
            await show_compare_seasons(
                callback.message,
                callback_data.model_copy(
                    update={"step": 1, "first": 0, "year": 0, "page": 0}
                ),
                services=services,
            )
            return
        await render_and_send_comparison(
            callback.message,
            callback_data.p1,
            callback_data.p2,
            compare_mode="season",
            season1=first,
            season2=period,
            is_edit=True,
            services=services,
        )


# Injected services (defaults instantiated, overridable in tests)


async def render_and_send_comparison(
    target_message: Message,
    p1_id: int,
    p2_id: int,
    compare_mode: str = "career",
    season: Optional[str] = None,
    season1: Optional[str] = None,
    season2: Optional[str] = None,
    is_edit: bool = False,
    *,
    services: HandlerServices,
) -> None:
    """Build and display Head-to-Head comparison screen."""
    try:
        compare_payload = await services.analytics.build_compare_payload(
            player1_id=p1_id,
            player2_id=p2_id,
            season=season,
            compare_mode=compare_mode,  # type: ignore[arg-type]
            season1=season1,
            season2=season2,
        )
        text = await asyncio.to_thread(format_head_to_head_screen, compare_payload)
        kb = get_compare_screen_kb(
            player1_id=p1_id,
            player2_id=p2_id,
            current_mode=compare_mode,
            season1=compare_payload.player_1.season,
            season2=compare_payload.player_2.season,
        )

        if is_edit:
            await target_message.edit_text(text=text, reply_markup=kb)
        else:
            await target_message.answer(text=text, reply_markup=kb)
    except StatsServiceUnavailableError as exc:
        err_text = f"⚠️ {exc.user_friendly_message}"
        kb = get_compare_cancel_kb(player1_id=p1_id)
        if is_edit:
            await target_message.edit_text(text=err_text, reply_markup=kb)
        else:
            await target_message.answer(text=err_text, reply_markup=kb)
    except Exception as exc:
        logger.error(
            f"Error rendering comparison ({p1_id} vs {p2_id}): {exc}", exc_info=True
        )
        err_text = "⚠️ Не удалось загрузить данные для сравнения. Попробуйте позже."
        kb = get_compare_cancel_kb(player1_id=p1_id)
        if is_edit:
            await target_message.edit_text(text=err_text, reply_markup=kb)
        else:
            await target_message.answer(text=err_text, reply_markup=kb)


async def prompt_compare_mode(
    target_message: Message,
    p1_id: int,
    p2_id: int,
    is_edit: bool = False,
    *,
    services: HandlerServices,
) -> None:
    """Display interactive mode selection keyboard: Career vs Season."""
    try:
        p1_bio = await services.players.get_player_bio(p1_id)
        p2_bio = await services.players.get_player_bio(p2_id)
        p1_name = getattr(p1_bio, "name", f"Игрок #{p1_id}")
        p2_name = getattr(p2_bio, "name", f"Игрок #{p2_id}")
    except Exception:
        p1_name = f"Игрок #{p1_id}"
        p2_name = f"Игрок #{p2_id}"

    text = (
        f"⚖️ <b>Сравнение игроков: {p1_name} vs {p2_name}</b>\n\n"
        "Выберите режим сравнения:\n"
        "• <b>🏆 За всю карьеру</b> — сопоставление средних показателей за карьеру\n"
        "• <b>🗓 По сезонам</b> — сопоставление показателей в регулярном сезоне"
    )
    kb = get_compare_mode_kb(player1_id=p1_id, player2_id=p2_id)
    if is_edit:
        await target_message.edit_text(text=text, reply_markup=kb)
    else:
        await target_message.answer(text=text, reply_markup=kb)


@router.callback_query(PlayerNavCallback.filter(F.action == "compare"))
@router.callback_query(CompareNavCallback.filter(F.action.in_({"start", "retry"})))
async def handle_start_compare(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    """Start comparison flow: prompt user for second player's name and transition to FSM state."""
    await callback.answer()

    p1_id = 0
    if callback.data:
        if callback.data.startswith("pnav:"):
            cb_nav = PlayerNavCallback.unpack(callback.data)
            p1_id = cb_nav.player_id
        elif callback.data.startswith("cmp:"):
            cb_cmp = CompareNavCallback.unpack(callback.data)
            p1_id = cb_cmp.p1

    await state.update_data(player1_id=p1_id)
    await state.set_state(ComparisonState.waiting_for_second_player)

    prompt_text = (
        "⚖️ <b>Сравнение игроков (Head-to-Head)</b>\n\n"
        "Введите имя или фамилию второго игрока для сравнения\n"
        "(например, <i>Curry</i>, <i>Леброн</i> или <i>Дончич</i>):"
    )
    kb = get_compare_cancel_kb(player1_id=p1_id)
    if callback.message:
        await callback.message.edit_text(text=prompt_text, reply_markup=kb)


@router.callback_query(CompareNavCallback.filter(F.action == "cancel"))
async def handle_cancel_compare(
    callback: CallbackQuery,
    callback_data: CompareNavCallback,
    state: FSMContext,
    session: AsyncSession | None = None,
    *,
    services: HandlerServices,
) -> None:
    """Cancel comparison flow and return to primary player card."""
    await callback.answer()
    await state.clear()
    from bot.players.handlers import send_player_card

    p1_id = callback_data.p1
    if callback.message and p1_id:
        await send_player_card(
            callback.message, player_id=p1_id, is_edit=True, services=services, session=session
        )


@router.callback_query(CompareNavCallback.filter(F.action.in_({"career", "season"})))
async def handle_compare_mode_choice(
    callback: CallbackQuery,
    callback_data: CompareNavCallback,
    state: FSMContext,
    *,
    services: HandlerServices,
) -> None:
    """Handle mode button click: 'career' or 'season'."""
    mode = (
        callback_data.action
        if callback_data.action in ("career", "season")
        else (callback_data.mode or "career")
    )

    if mode == "season":
        await callback.answer()
        await state.clear()
        if callback.message:
            await show_compare_seasons(
                callback.message,
                CompareSeasonCallback(p1=callback_data.p1, p2=callback_data.p2, step=1),
                services=services,
            )
        return

    await callback.answer()
    await state.clear()
    p1_id = callback_data.p1
    p2_id = callback_data.p2
    if callback.message:
        await render_and_send_comparison(
            callback.message,
            p1_id,
            p2_id,
            compare_mode="career",
            is_edit=True,
            services=services,
        )


@router.callback_query(
    CompareNavCallback.filter(F.action.in_({"modes", "mode_select"}))
)
async def handle_prompt_modes(
    callback: CallbackQuery,
    callback_data: CompareNavCallback,
    *,
    services: HandlerServices,
) -> None:
    """Display interactive mode selection keyboard: Career vs Season."""
    await callback.answer()
    if callback.message:
        await prompt_compare_mode(
            callback.message,
            callback_data.p1,
            callback_data.p2,
            is_edit=True,
            services=services,
        )


@router.callback_query(CompareNavCallback.filter(F.action == "pick"))
async def handle_candidate_pick(
    callback: CallbackQuery,
    callback_data: CompareNavCallback,
    state: FSMContext,
    *,
    services: HandlerServices,
) -> None:
    """Handle candidate button selection and render Head-to-Head comparison screen."""
    await callback.answer()
    await state.clear()
    p1_id = callback_data.p1
    p2_id = callback_data.p2
    mode = (
        callback_data.mode if callback_data.mode in ("career", "season") else "career"
    )
    if callback.message:
        await render_and_send_comparison(
            callback.message,
            p1_id,
            p2_id,
            compare_mode=mode,
            is_edit=True,
            services=services,
        )


@router.message(ComparisonState.waiting_for_second_player, InlineMagicFilter(F.text))
async def handle_second_player_input(
    message: Message,
    state: FSMContext,
    player_repo: Optional[PlayerRepository] = None,
    team_repo=None,
    user_pref_repo=None,
    *,
    services: HandlerServices,
) -> None:
    """Process user text input with RapidFuzz and resolve candidates or direct comparison."""
    query = (message.text or "").strip()
    if not query:
        return

    # Guard: if user clicked a persistent main menu button or typed a command while in FSM
    system_menu_targets: set[str] = {
        "🏀 Команды",
        "📦 Архив сезонов",
        "📜 Архив сезонов",
        "📅 Матчи дня",
        "📚 База знаний / Глоссарий",
        "💡 Справка по статам",
        "🔍 Поиск игрока",
        "Главное меню",
        "🏠 Главное меню",
    }
    if (
        query in system_menu_targets
        or query.startswith("/")
        or query.startswith("⭐ Мой клуб")
    ):
        await state.clear()
        if query == "🏀 Команды" or query == "/teams":
            from bot.teams.handlers import cmd_teams_hub

            await cmd_teams_hub(message)
            return
        elif query in ("📦 Архив сезонов", "📜 Архив сезонов") or query == "/archive":
            from bot.archive.handlers import cmd_archive_menu

            await cmd_archive_menu(message)
            return
        elif query == "📅 Матчи дня" or query == "/games":
            from bot.live.handlers import cmd_scoreboard

            await cmd_scoreboard(message, services=services)
            return
        elif (
            query in ("📚 База знаний / Глоссарий", "💡 Справка по статам", "Глоссарий")
            or query == "/glossary"
        ):
            from bot.glossary.handlers import handle_glossary_command

            await handle_glossary_command(message)
            return
        elif query == "🔍 Поиск игрока":
            await message.answer(
                "✍️ Введите имя или фамилию игрока (например, <i>Curry</i> или <i>Леброн</i>):"
            )
            return
        elif query.startswith("⭐ Мой клуб"):
            from bot.teams.handlers import cmd_my_favorite_team

            await cmd_my_favorite_team(
                message,
                team_repo=team_repo,
                user_pref_repo=user_pref_repo,
                services=services,
            )
            return
        elif query in ("/start", "/menu", "Главное меню", "🏠 Главное меню"):
            from bot.keyboards.common import get_main_menu_kb_for_user

            user_id = message.from_user.id if message.from_user else None
            reply_kb = await get_main_menu_kb_for_user(user_id=user_id)
            await message.answer(
                "🏠 Главное меню NBA Stats Bot:", reply_markup=reply_kb
            )
            return

    data = await state.get_data()
    p1_id = int(data.get("player1_id") or 0)

    # Ensure search service has dataset
    repo = player_repo
    if not services.search.players:
        if repo:
            await services.search.load_from_repository(repo)
        else:
            raise StatsServiceUnavailableError("Поиск игроков ещё не подготовлен.")

    results = services.search.search(query, limit=6)
    valid_candidates = []
    for c in results:
        cid = int(c.get("id") if isinstance(c, dict) else getattr(c, "id", 0))
        if cid != p1_id:
            valid_candidates.append(c)

    if not results:
        await message.answer(
            text=f"❌ Игрок по запросу «<b>{query}</b>» не найден в базе данных.\n"
            "Попробуйте ввести другое имя или фамилию:",
            reply_markup=get_compare_cancel_kb(player1_id=p1_id),
        )
        return

    if not valid_candidates:
        # User entered the same player's name
        await message.answer(
            text="⚠️ Нельзя сравнивать игрока с самим собой!\n"
            "Введите имя или фамилию <b>другого</b> игрока:",
            reply_markup=get_compare_cancel_kb(player1_id=p1_id),
        )
        return

    if len(valid_candidates) == 1:
        first = valid_candidates[0]
        p2_id = int(
            first.get("id") if isinstance(first, dict) else getattr(first, "id", 0)
        )
        await state.clear()
        await render_and_send_comparison(
            message, p1_id, p2_id, is_edit=False, services=services
        )
    else:
        await message.answer(
            text="🔍 <b>Найдено несколько кандидатов.</b>\n"
            "Выберите второго игрока для сравнения:",
            reply_markup=get_compare_candidates_kb(
                player1_id=p1_id, candidates=valid_candidates[:5]
            ),
        )
