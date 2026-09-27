"""Keyboard builders and typed CallbackData for player card navigation."""
from typing import Sequence
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.schemas.stats import PlayerSeasonSummaryDTO


class PlayerNavCallback(CallbackData, prefix="pnav"):
    """Typed callback payload for player interactive card transitions."""
    player_id: int
    action: str  # "card", "current", "career", "seasons", "season_detail", "gamelog", "advanced", "back_search", "menu"
    sub_key: str = ""  # Optional season_id or sub-context
    page: int = 1


def get_player_card_kb(player_id: int, is_active: bool) -> InlineKeyboardMarkup:
    """Build the primary 5-branch interactive navigation keyboard for a player's card."""
    buttons: list[list[InlineKeyboardButton]] = []

    # Row 1: Current Season (if active) and Career Totals
    row_1: list[InlineKeyboardButton] = []
    if is_active:
        row_1.append(
            InlineKeyboardButton(
                text="📊 Текущий сезон",
                callback_data=PlayerNavCallback(player_id=player_id, action="current").pack()
            )
        )
    row_1.append(
        InlineKeyboardButton(
            text="🏆 Карьера",
            callback_data=PlayerNavCallback(player_id=player_id, action="career").pack()
        )
    )
    buttons.append(row_1)

    # Row 2: Seasons List and Game Log
    buttons.append([
        InlineKeyboardButton(
            text="🗓 Сезоны",
            callback_data=PlayerNavCallback(player_id=player_id, action="seasons", page=1).pack()
        ),
        InlineKeyboardButton(
            text="📅 Game Log",
            callback_data=PlayerNavCallback(player_id=player_id, action="gamelog").pack()
        ),
    ])

    # Row 3: Advanced Analytics
    buttons.append([
        InlineKeyboardButton(
            text="📈 Advanced метрики",
            callback_data=PlayerNavCallback(player_id=player_id, action="advanced").pack()
        )
    ])

    # Row 4: Navigation Back / Main Menu
    buttons.append([
        InlineKeyboardButton(
            text="⬅️ Назад к поиску",
            callback_data=PlayerNavCallback(player_id=player_id, action="back_search").pack()
        ),
        InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data=PlayerNavCallback(player_id=player_id, action="menu").pack()
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_seasons_paginator_kb(
    player_id: int,
    seasons: Sequence[PlayerSeasonSummaryDTO],
    page: int = 1,
    page_size: int = 8
) -> InlineKeyboardMarkup:
    """Build a paginated grid keyboard for browsing career seasons."""
    total_seasons = len(seasons)
    total_pages = max(1, (total_seasons + page_size - 1) // page_size)
    current_page = max(1, min(page, total_pages))

    start_idx = (current_page - 1) * page_size
    end_idx = start_idx + page_size
    page_seasons = seasons[start_idx:end_idx]

    buttons: list[list[InlineKeyboardButton]] = []

    # Grid of seasons (3 buttons per row)
    grid_row: list[InlineKeyboardButton] = []
    for s in page_seasons:
        button_text = f"{s.season_id} ({s.team_abbreviation})"
        grid_row.append(
            InlineKeyboardButton(
                text=button_text,
                callback_data=PlayerNavCallback(
                    player_id=player_id,
                    action="season_detail",
                    sub_key=s.season_id,
                    page=current_page
                ).pack()
            )
        )
        if len(grid_row) == 2:  # 2 columns for clean readable button labels
            buttons.append(grid_row)
            grid_row = []

    if grid_row:
        buttons.append(grid_row)

    # Pagination navigation row (only if more than 1 page)
    if total_pages > 1:
        nav_row: list[InlineKeyboardButton] = []
        if current_page > 1:
            nav_row.append(
                InlineKeyboardButton(
                    text="◀️ Пред.",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="seasons",
                        page=current_page - 1
                    ).pack()
                )
            )
        nav_row.append(
            InlineKeyboardButton(
                text=f"Стр. {current_page}/{total_pages}",
                callback_data=PlayerNavCallback(
                    player_id=player_id,
                    action="seasons",
                    page=current_page
                ).pack()
            )
        )
        if current_page < total_pages:
            nav_row.append(
                InlineKeyboardButton(
                    text="След. ▶️",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="seasons",
                        page=current_page + 1
                    ).pack()
                )
            )
        buttons.append(nav_row)

    # Return to main player card
    buttons.append([
        InlineKeyboardButton(
            text="⬅️ Назад в карточку игрока",
            callback_data=PlayerNavCallback(player_id=player_id, action="card").pack()
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_back_to_card_kb(player_id: int) -> InlineKeyboardMarkup:
    """Build a simple back button returning to the main player card."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⬅️ Назад в карточку игрока",
                    callback_data=PlayerNavCallback(player_id=player_id, action="card").pack()
                )
            ]
        ]
    )
