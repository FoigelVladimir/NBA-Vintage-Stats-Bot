"""Common command and message handlers for user interaction."""
from html import escape
from bot.security.validation import integer
from typing import Optional
from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.team import TeamRepository
from bot.database.repositories.user_preference_repository import UserPreferenceRepository
from bot.keyboards import get_main_keyboard, get_main_menu_kb_for_user, get_players_inline_keyboard
from bot.schemas.player import PlayerDetail
from bot.services.player_search import PlayerSearchService
from sqlalchemy.ext.asyncio import AsyncSession

router = Router(name="common_router")
player_search_service = PlayerSearchService()


@router.message(CommandStart())
async def handle_cmd_start(
    message: Message,
    user_pref_repo: Optional[UserPreferenceRepository] = None,
    team_repo: Optional[TeamRepository] = None,
    session: Optional[AsyncSession] = None,
) -> None:
    """Handle /start command by welcoming the user and presenting main navigation.

    Args:
        message: Incoming aiogram Message object.
        user_pref_repo: Optional UserPreferenceRepository.
        team_repo: Optional TeamRepository.
        session: Optional SQLAlchemy AsyncSession.
    """
    user_id = message.from_user.id if message.from_user else None
    reply_kb = await get_main_menu_kb_for_user(user_id=user_id, session=session)

    welcome_text = (
        "👋 <b>Добро пожаловать в NBA Stats Bot!</b>\n\n"
        "Здесь вы можете получить актуальную и историческую статистику NBA:\n"
        "• Мгновенный поиск любого игрока (на русском или английском)\n"
        "• Информация о командах и дивизионах\n"
        "• Табло матчей игрового дня и Live-результаты\n"
        "• Исторический архив сезонов и чемпионов\n\n"
        "🔍 Чтобы найти игрока, просто напишите его имя (например, <i>Леброн</i> или <i>Curry</i>)."
    )
    await message.answer(welcome_text, reply_markup=reply_kb)


@router.message(Command("help"))
async def handle_cmd_help(message: Message) -> None:
    """Handle /help command with search instructions and examples.

    Args:
        message: Incoming aiogram Message object.
    """
    help_text = (
        "📖 <b>Как пользоваться ботом:</b>\n\n"
        "1. Введите фамилию или имя баскетболиста (на русском или английском).\n"
        "   Примеры:\n"
        "   • <code>Леброн</code> или <code>Леброн Джеймс</code>\n"
        "   • <code>Curry</code> или <code>Стефен Карри</code>\n"
        "   • <code>Jordan</code> или <code>Майкл Джордан</code>\n"
        "   • <code>Дончич</code>, <code>Йокич</code>, <code>Вембаньяма</code>\n\n"
        "2. Выберите нужного игрока из предложенного списка для просмотра статистики."
    )
    await message.answer(help_text)


@router.message(F.text == "🔍 Поиск игрока")
async def handle_search_button(message: Message) -> None:
    """Prompt user to type player name upon clicking search button.

    Args:
        message: Incoming aiogram Message object.
    """
    await message.answer(
        "✍️ Введите имя или фамилию игрока (например, <i>Curry</i> или <i>Леброн</i>):"
    )


@router.message(F.text == "🏀 Команды")
async def handle_teams_button(message: Message) -> None:
    """Delegate to Teams Hub handler."""
    from bot.handlers.team import cmd_teams_hub
    await cmd_teams_hub(message)


@router.message(F.text.in_({"📦 Архив сезонов", "📜 Архив сезонов"}))
async def handle_archive_button(message: Message) -> None:
    """Delegate to Historical Archive Hub handler."""
    from bot.handlers.archive import cmd_archive_menu
    await cmd_archive_menu(message)


@router.message(F.text.in_(["💡 Справка по статам", "📚 База знаний / Глоссарий", "/glossary"]))
async def handle_glossary_button(message: Message) -> None:
    """Delegate to Metrics Glossary Hub handler."""
    from bot.handlers.glossary import handle_glossary_command
    await handle_glossary_command(message)


@router.callback_query(F.data.startswith("player_"))
async def handle_player_callback(
    callback: CallbackQuery,
    player_repo: Optional[PlayerRepository] = None
) -> None:
    """Handle user click on a player inline button and display interactive card.

    Args:
        callback: Incoming aiogram CallbackQuery object.
        player_repo: Injected PlayerRepository from middleware (optional).
    """
    if not callback.data:
        await callback.answer("Ошибка запроса.", show_alert=True)
        return

    try:
        player_id = integer(callback.data.removeprefix("player_"))
    except (IndexError, ValueError):
        await callback.answer("Некорректный ID игрока.", show_alert=True)
        return

    await callback.answer()
    from bot.handlers.player import send_player_card
    await send_player_card(callback.message, player_id=player_id, is_edit=False)


@router.message(F.text)
async def handle_player_search_message(
    message: Message,
    player_repo: Optional[PlayerRepository] = None
) -> None:
    """Handle text input by executing fuzzy search against NBA players dataset.

    Args:
        message: Incoming aiogram Message object containing search query.
        player_repo: Injected PlayerRepository from middleware (optional).
    """
    query = (message.text or "").strip()
    if len(message.text or "") > 128:
        await message.answer("Поисковый запрос слишком длинный. Максимум — 128 символов.")
        return
    if not query:
        return
    if not player_search_service.players and player_repo:
        await player_search_service.load_from_repository(player_repo)

    results = player_search_service.search(query, limit=5)

    if not results:
        await message.answer(
            f"😕 По запросу «<b>{escape(str(query))}</b>» ничего не найдено.\n"
            "Попробуйте уточнить фамилию или написать на английском языке."
        )
        return

    reply_text = f"🔍 <b>Результаты поиска для «{escape(str(query))}»:</b>\nВыберите игрока:"
    await message.answer(
        reply_text,
        reply_markup=get_players_inline_keyboard(results)
    )


@router.callback_query(F.data.in_(["main_menu", "nav:main_menu", "to_main_menu", "arch_main_menu", "menu_home"]))
async def handle_callback_main_menu(
    callback: CallbackQuery,
    state: Optional[FSMContext] = None,
    user_pref_repo: Optional[UserPreferenceRepository] = None,
    team_repo: Optional[TeamRepository] = None,
    session: Optional[AsyncSession] = None,
) -> None:
    """Handle returning to main menu via inline button: reset state, edit or send main menu."""
    await callback.answer()
    if state:
        await state.clear()

    user_id = callback.from_user.id if callback.from_user else None
    reply_markup = await get_main_menu_kb_for_user(user_id=user_id, session=session)

    welcome_text = (
        "👋 <b>Добро пожаловать в NBA Stats Bot!</b>\n\n"
        "Здесь вы можете получить актуальную и историческую статистику NBA:\n"
        "• Мгновенный поиск любого игрока (на русском или английском)\n"
        "• Информация о командах и дивизионах\n"
        "• Табло матчей игрового дня и Live-результаты\n"
        "• Исторический архив сезонов и чемпионов\n\n"
        "🔍 Чтобы найти игрока, просто напишите его имя (например, <i>Леброн</i> или <i>Curry</i>)."
    )
    if callback.message:
        await callback.message.answer(welcome_text, reply_markup=reply_markup)
