"""Keyboards package exposing all navigation layouts."""
from typing import Any, Sequence
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from bot.keyboards.archive import (
    ArchiveNavCallback,
    get_all_nba_kb,
    get_all_star_kb,
    get_decade_seasons_kb,
    get_decades_kb,
    get_season_card_kb,
)
from bot.keyboards.player import (
    CompareNavCallback,
    PlayerNavCallback,
    get_back_to_card_kb,
    get_compare_cancel_kb,
    get_compare_candidates_kb,
    get_compare_screen_kb,
    get_gamelog_kb,
    get_player_card_kb,
    get_seasons_paginator_kb,
)
from bot.keyboards.team import (
    TEAM_EMOJIS,
    TeamNavCallback,
    get_conference_teams_kb,
    get_standings_kb,
    get_team_card_kb,
    get_team_roster_kb,
    get_team_stats_kb,
    get_teams_hub_kb,
)
from bot.schemas.player import PlayerSearchResult


def get_main_keyboard() -> ReplyKeyboardMarkup:
    """Return the persistent main reply keyboard with navigation hubs."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔍 Поиск игрока")],
            [KeyboardButton(text="🏀 Команды"), KeyboardButton(text="📦 Архив сезонов")],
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
    "get_gamelog_kb",
    "TeamNavCallback",
    "TEAM_EMOJIS",
    "get_teams_hub_kb",
    "get_conference_teams_kb",
    "get_team_card_kb",
    "get_team_roster_kb",
    "get_team_stats_kb",
    "get_standings_kb",
    "ArchiveNavCallback",
    "get_decades_kb",
    "get_decade_seasons_kb",
    "get_season_card_kb",
    "get_all_nba_kb",
    "get_all_star_kb",
    "CompareNavCallback",
    "get_compare_cancel_kb",
    "get_compare_candidates_kb",
    "get_compare_screen_kb",
]
