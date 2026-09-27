"""Keyboard layouts and builders for the Telegram interface."""
from typing import Any, Sequence
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from bot.schemas.player import PlayerSearchResult


def get_main_keyboard() -> ReplyKeyboardMarkup:
    """Return the persistent main reply keyboard with navigation hubs.

    Returns:
        ReplyKeyboardMarkup with standard actions.
    """
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔍 Поиск игрока")],
            [KeyboardButton(text="🏀 Команды"), KeyboardButton(text="📜 Архив сезонов")],
        ],
        resize_keyboard=True
    )


def get_players_inline_keyboard(
    players: Sequence[PlayerSearchResult | dict[str, Any]]
) -> InlineKeyboardMarkup:
    """Build an inline keyboard presenting search results to the user.

    Args:
        players: Sequence of PlayerSearchResult objects or player dicts.

    Returns:
        InlineKeyboardMarkup where each button targets 'player_{id}'.
    """
    buttons: list[list[InlineKeyboardButton]] = []
    for player in players:
        if isinstance(player, dict):
            p_id = player["id"]
            name = player["full_name"]
            is_active = player.get("is_active", False)
        else:
            p_id = player.id
            name = player.full_name
            is_active = player.is_active

        badge = "🟢" if is_active else "⚪"
        button_text = f"{badge} {name}"
        buttons.append([
            InlineKeyboardButton(text=button_text, callback_data=f"player_{p_id}")
        ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)
