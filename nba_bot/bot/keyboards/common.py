"""Common keyboards for bot navigation and main menu."""
from typing import Any, Optional, Sequence
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from bot.schemas.player import PlayerSearchResult


def get_main_keyboard(favorite_team_tri: Optional[str] = None) -> ReplyKeyboardMarkup:
    """Return the persistent main reply keyboard with navigation hubs and optional favorite team."""
    rows: list[list[KeyboardButton]] = [
        [KeyboardButton(text="🔍 Поиск игрока")],
    ]
    if favorite_team_tri:
        rows.append([KeyboardButton(text=f"⭐ Мой клуб ({favorite_team_tri})")])

    rows.extend([
        [KeyboardButton(text="🏀 Команды"), KeyboardButton(text="📦 Архив сезонов")],
        [KeyboardButton(text="📅 Матчи дня"), KeyboardButton(text="💡 Справка по статам")],
    ])

    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
    )


def get_players_inline_keyboard(
    players: Sequence[PlayerSearchResult | dict[str, Any]]
) -> InlineKeyboardMarkup:
    """Build an inline keyboard presenting search results to the user."""
    from bot.keyboards import get_players_inline_keyboard as _base_get_players
    return _base_get_players(players)


__all__ = [
    "get_main_keyboard",
    "get_players_inline_keyboard",
]
