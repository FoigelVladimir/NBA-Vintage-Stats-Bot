"""Common command and message handlers for user interaction."""
from typing import Optional
from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message

from bot.database.repositories.player import PlayerRepository
from bot.keyboards import get_main_keyboard, get_players_inline_keyboard
from bot.schemas.player import PlayerDetail
from bot.services.player_search import PlayerSearchService

router = Router(name="common_router")
player_search_service = PlayerSearchService()


@router.message(CommandStart())
async def handle_cmd_start(message: Message) -> None:
    """Handle /start command by welcoming the user and presenting main navigation.

    Args:
        message: Incoming aiogram Message object.
    """
    welcome_text = (
        "👋 <b>Добро пожаловать в NBA Stats Bot!</b>\n\n"
        "Здесь вы можете получить актуальную и историческую статистику NBA:\n"
        "• Мгновенный поиск любого игрока (на русском или английском)\n"
        "• Информация о командах и дивизионах\n"
        "• Исторический архив сезонов и чемпионов\n\n"
        "🔍 Чтобы найти игрока, просто напишите его имя (например, <i>Леброн</i> или <i>Curry</i>)."
    )
    await message.answer(welcome_text, reply_markup=get_main_keyboard())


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
    """Placeholder response for Teams Hub.

    Args:
        message: Incoming aiogram Message object.
    """
    await message.answer("🏀 <b>Хаб «Команды»</b> находится в разработке (Спринт 2).")


@router.message(F.text == "📜 Архив сезонов")
async def handle_archive_button(message: Message) -> None:
    """Placeholder response for Season Archive Hub.

    Args:
        message: Incoming aiogram Message object.
    """
    await message.answer("📜 <b>Хаб «Архив сезонов»</b> находится в разработке (Спринт 2).")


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
        player_id = int(callback.data.split("_")[1])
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
    # Lazy load players if cache is empty
    if not player_search_service.players and player_repo:
        await player_search_service.load_from_repository(player_repo)

    query = (message.text or "").strip()
    if not query:
        return

    results = player_search_service.search(query, limit=5)

    if not results:
        await message.answer(
            f"😕 По запросу «<b>{query}</b>» ничего не найдено.\n"
            "Попробуйте уточнить фамилию или написать на английском языке."
        )
        return

    reply_text = f"🔍 <b>Результаты поиска для «{query}»:</b>\nВыберите игрока:"
    await message.answer(
        reply_text,
        reply_markup=get_players_inline_keyboard(results)
    )
