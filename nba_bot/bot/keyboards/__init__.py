"""Keyboards package exposing all navigation layouts."""
from bot.keyboards.player import (
    PlayerNavCallback,
    get_back_to_card_kb,
    get_player_card_kb,
    get_seasons_paginator_kb,
)
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from bot.schemas.player import PlayerSearchResult
from typing import Any, Sequence


def get_main_keyboard() -> ReplyKeyboardMarkup:
    """Return the persistent main reply keyboard with navigation hubs."""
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
    """Build an inline keyboard presenting search results to the user."""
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
        # Compatible with both legacy and new callback structures
        buttons.append([
            InlineKeyboardButton(
                text=button_text,
                callback_data=PlayerNavCallback(player_id=p_id, action="card").pack()
            )
        ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


__all__ = [
    "get_main_keyboard",
    "get_players_inline_keyboard",
    "PlayerNavCallback",
    "get_player_card_kb",
    "get_seasons_paginator_kb",
    "get_back_to_card_kb",
]
