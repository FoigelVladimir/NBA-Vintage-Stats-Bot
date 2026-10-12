"""End-to-End (E2E) tests simulating user interactions with the Telegram bot."""
import pytest
from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardMarkup

from bot.handlers import player as player_module
from bot.handlers.common import (
    handle_archive_button,
    handle_cmd_help,
    handle_cmd_start,
    handle_player_callback,
    handle_player_search_message,
    handle_search_button,
    handle_teams_button,
    player_search_service,
)
from tests.conftest import (
    MockStatsProvider,
    SAMPLE_PLAYERS_DATA,
    create_mock_callback,
    create_mock_message,
)


@pytest.fixture(autouse=True)
def setup_test_environment(monkeypatch):
    """Ensure search service and stats provider are mocked for clean, fast E2E flows."""
    player_search_service.set_players(SAMPLE_PLAYERS_DATA)
    original_provider = player_module.stats_provider
    player_module.stats_provider = MockStatsProvider()
    monkeypatch.setattr("bot.handlers.common.stats_provider", player_module.stats_provider)
    yield
    player_module.stats_provider = original_provider


@pytest.mark.asyncio
async def test_e2e_cmd_start():
    """E2E Test: User sends /start command and receives welcome message with persistent keyboard."""
    message = create_mock_message("/start")

    await handle_cmd_start(message)

    message.answer.assert_called_once()
    args, kwargs = message.answer.call_args
    reply_text = args[0]
    reply_markup = kwargs.get("reply_markup")

    assert "Добро пожаловать в NBA Stats Bot!" in reply_text
    assert isinstance(reply_markup, ReplyKeyboardMarkup)
    button_texts = [btn.text for row in reply_markup.keyboard for btn in row]
    assert "🔍 Поиск игрока" in button_texts
    assert "🏀 Команды" in button_texts
    assert any("Архив сезонов" in b for b in button_texts)


@pytest.mark.asyncio
async def test_e2e_cmd_help():
    """E2E Test: User sends /help command and receives usage guidelines."""
    message = create_mock_message("/help")

    await handle_cmd_help(message)

    message.answer.assert_called_once()
    args, _ = message.answer.call_args
    assert "Как пользоваться ботом:" in args[0]
    assert "Леброн" in args[0]
    assert "Curry" in args[0]


@pytest.mark.asyncio
async def test_e2e_navigation_buttons():
    """E2E Test: User clicks reply navigation buttons."""
    # Search button
    search_msg = create_mock_message("🔍 Поиск игрока")
    await handle_search_button(search_msg)
    assert "Введите имя или фамилию игрока" in search_msg.answer.call_args[0][0]

    # Teams button
    teams_msg = create_mock_message("🏀 Команды")
    await handle_teams_button(teams_msg)
    call_args = teams_msg.answer.call_args
    sent_text = call_args[0][0] if call_args[0] else call_args.kwargs.get("text", "")
    assert "Хаб" in sent_text

    # Archive button
    archive_msg = create_mock_message("📦 Архив сезонов")
    await handle_archive_button(archive_msg)
    call_args_arch = archive_msg.answer.call_args
    sent_text_arch = call_args_arch[0][0] if call_args_arch[0] else call_args_arch.kwargs.get("text", "")
    assert "Архив" in sent_text_arch


@pytest.mark.asyncio
async def test_e2e_search_curry_flow():
    """E2E Test: User sends 'Curry' and receives inline keyboard with Stephen Curry."""
    message = create_mock_message("Curry")

    await handle_player_search_message(message)

    message.answer.assert_called_once()
    args, kwargs = message.answer.call_args
    reply_text = args[0]
    reply_markup = kwargs.get("reply_markup")

    assert "Результаты поиска для «Curry»" in reply_text
    assert isinstance(reply_markup, InlineKeyboardMarkup)

    inline_buttons = [btn for row in reply_markup.inline_keyboard for btn in row]
    assert any("Stephen Curry" in btn.text for btn in inline_buttons)
    assert any("201939" in btn.callback_data for btn in inline_buttons)


@pytest.mark.asyncio
async def test_e2e_search_lebron_cyrillic_flow():
    """E2E Test: User sends 'Леброн' and receives LeBron James option."""
    message = create_mock_message("Леброн")

    await handle_player_search_message(message)

    message.answer.assert_called_once()
    args, kwargs = message.answer.call_args
    reply_text = args[0]
    reply_markup = kwargs.get("reply_markup")

    assert "Результаты поиска для «Леброн»" in reply_text
    assert isinstance(reply_markup, InlineKeyboardMarkup)

    inline_buttons = [btn for row in reply_markup.inline_keyboard for btn in row]
    assert any("LeBron James" in btn.text for btn in inline_buttons)
    assert any("2544" in btn.callback_data for btn in inline_buttons)


@pytest.mark.asyncio
async def test_e2e_search_jordan_flow():
    """E2E Test: User sends 'Jordan' and receives Michael Jordan option."""
    message = create_mock_message("Jordan")

    await handle_player_search_message(message)

    message.answer.assert_called_once()
    args, kwargs = message.answer.call_args
    reply_text = args[0]
    reply_markup = kwargs.get("reply_markup")

    assert "Результаты поиска для «Jordan»" in reply_text
    assert isinstance(reply_markup, InlineKeyboardMarkup)

    inline_buttons = [btn for row in reply_markup.inline_keyboard for btn in row]
    assert any("Michael Jordan" in btn.text for btn in inline_buttons)
    assert any("893" in btn.callback_data for btn in inline_buttons)


@pytest.mark.asyncio
async def test_e2e_player_callback_details_flow():
    """E2E Test: User clicks inline button for LeBron James and receives card."""
    chat_msg = create_mock_message("placeholder")
    callback = create_mock_callback("player_2544", message=chat_msg)

    await handle_player_callback(callback)

    callback.answer.assert_called_once()
    assert chat_msg.answer_photo.called or chat_msg.answer.called

    if chat_msg.answer_photo.called:
        details_text = chat_msg.answer_photo.call_args.kwargs["caption"]
    elif "text" in chat_msg.answer.call_args.kwargs:
        details_text = chat_msg.answer.call_args.kwargs["text"]
    else:
        details_text = chat_msg.answer.call_args[0][0]

    assert "LeBron James" in details_text
    assert "Lakers" in details_text and "Статус:" not in details_text


@pytest.mark.asyncio
async def test_e2e_player_callback_inactive_details_flow():
    """E2E Test: User clicks inline button for Michael Jordan and receives inactive details card."""
    chat_msg = create_mock_message("placeholder")
    callback = create_mock_callback("player_893", message=chat_msg)

    await handle_player_callback(callback)

    callback.answer.assert_called_once()
    assert chat_msg.answer_photo.called or chat_msg.answer.called

    if chat_msg.answer_photo.called:
        details_text = chat_msg.answer_photo.call_args.kwargs["caption"]
    elif "text" in chat_msg.answer.call_args.kwargs:
        details_text = chat_msg.answer.call_args.kwargs["text"]
    else:
        details_text = chat_msg.answer.call_args[0][0]

    assert "Michael Jordan" in details_text
    assert "Завершил карьеру" in details_text


@pytest.mark.asyncio
async def test_e2e_search_no_results_flow():
    """E2E Test: User sends non-existent query and receives not-found notice."""
    message = create_mock_message("unknownplayerxyz12345")

    await handle_player_search_message(message)

    message.answer.assert_called_once()
    reply_text = message.answer.call_args[0][0]
    assert "ничего не найдено" in reply_text
