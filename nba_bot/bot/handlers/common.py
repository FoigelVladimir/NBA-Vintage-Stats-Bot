"""Common command and message handlers for user interaction."""
from html import escape
from typing import Optional

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import config
from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.team import TeamRepository
from bot.database.repositories.user_preference_repository import (
    UserPreferenceRepository,
)
from bot.filters import InlineMagicFilter
from bot.keyboards import get_main_menu_kb_for_user, get_players_inline_keyboard
from bot.services.handler_services import HandlerServices

router = Router(name="common_router")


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
        f"👋 <b>Добро пожаловать в {escape(config.public_name)}!</b>\n\n"
        "Историческая статистика NBA с обозначенными границами покрытия:\n"
        "• Мгновенный поиск любого игрока (на русском или английском)\n"
        "• Информация о командах и дивизионах\n"
        "• Матчи дня и live — экспериментальный раздел\n"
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
    help_text += "\n\nИсторические данные могут иметь пробелы; они обозначены на экранах. Live экспериментальный."
    if config.feedback_url:
        help_text += f"\nОбратная связь: {escape(config.feedback_url)}"
    await message.answer(help_text)


@router.message(InlineMagicFilter(F.text == "🔍 Поиск игрока"))
async def handle_search_button(message: Message) -> None:
    """Prompt user to type player name upon clicking search button.

    Args:
        message: Incoming aiogram Message object.
    """
    await message.answer(
        "✍️ Введите имя или фамилию игрока (например, <i>Curry</i> или <i>Леброн</i>):"
    )


@router.message(InlineMagicFilter(F.text == "🏀 Команды"))
async def handle_teams_button(message: Message) -> None:
    """Delegate to Teams Hub handler."""
    from bot.handlers.team import cmd_teams_hub

    await cmd_teams_hub(message)


@router.message(InlineMagicFilter(F.text.in_({"📦 Архив сезонов", "📜 Архив сезонов"})))
async def handle_archive_button(message: Message) -> None:
    """Delegate to Historical Archive Hub handler."""
    from bot.handlers.archive import cmd_archive_menu

    await cmd_archive_menu(message)


@router.message(
    InlineMagicFilter(F.text.in_(["💡 Справка по статам", "📚 База знаний / Глоссарий", "/glossary"]))
)
async def handle_glossary_button(message: Message) -> None:
    """Delegate to Metrics Glossary Hub handler."""
    from bot.handlers.glossary import handle_glossary_command

    await handle_glossary_command(message)


@router.callback_query(InlineMagicFilter(F.data.startswith("player_"), callback_prefixes=('player_',)))
async def handle_player_callback(
    callback: CallbackQuery,
    player_repo: Optional[PlayerRepository] = None,
    *,
    services: HandlerServices,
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
        player_id = int(callback.data.split("_")[1])
    except (IndexError, ValueError):
        await callback.answer("Некорректный ID игрока.", show_alert=True)
        return

    await callback.answer()
    from bot.handlers.player import send_player_card

    await send_player_card(
        callback.message, player_id=player_id, is_edit=False, services=services
    )


@router.message(InlineMagicFilter(F.text))
async def handle_player_search_message(
    message: Message,
    player_repo: Optional[PlayerRepository] = None,
    *,
    services: HandlerServices,
) -> None:
    """Handle text input by executing fuzzy search against NBA players dataset.

    Args:
        message: Incoming aiogram Message object containing search query.
        player_repo: Injected PlayerRepository from middleware (optional).
    """
    # Lazy load players if cache is empty
    if not services.search.players and player_repo:
        await services.search.load_from_repository(player_repo)

    query = (message.text or "").strip()
    if not query:
        return

    results = services.search.search(query, limit=5)
    # Bound before escaping so entities are never truncated halfway through.
    displayed_query = escape(query[:200] + ("…" if len(query) > 200 else ""))

    if not results:
        await message.answer(
            f"😕 По запросу «<b>{displayed_query}</b>» ничего не найдено.\n"
            "Попробуйте уточнить фамилию или написать на английском языке."
        )
        return

    reply_text = f"🔍 <b>Результаты поиска для «{displayed_query}»:</b>\nВыберите игрока:"
    await message.answer(reply_text, reply_markup=get_players_inline_keyboard(results))


@router.callback_query(
    InlineMagicFilter(F.data.in_(
        ["main_menu", "nav:main_menu", "to_main_menu", "arch_main_menu", "menu_home"]
    ), callback_prefixes=(), callback_exact=("main_menu", "nav:main_menu", "to_main_menu", "arch_main_menu", "menu_home"))
)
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
        f"👋 <b>Добро пожаловать в {escape(config.public_name)}!</b>\n\n"
        "Историческая статистика NBA с обозначенными границами покрытия:\n"
        "• Мгновенный поиск любого игрока (на русском или английском)\n"
        "• Информация о командах и дивизионах\n"
        "• Матчи дня и live — экспериментальный раздел\n"
        "• Исторический архив сезонов и чемпионов\n\n"
        "🔍 Чтобы найти игрока, просто напишите его имя (например, <i>Леброн</i> или <i>Curry</i>)."
    )
    if callback.message:
        await callback.message.answer(welcome_text, reply_markup=reply_markup)
